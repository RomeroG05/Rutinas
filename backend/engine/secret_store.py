"""Guarda claves de API sin dejarlas en texto plano cuando el sistema lo permite.

- Windows: cifradas con DPAPI (solo tu usuario de Windows puede descifrarlas).
- Linux: en el llavero del sistema (paquete `keyring`, si está instalado y hay
  un llavero activo); si no, en un archivo con permisos 0600 en tu carpeta de datos.
- Variables de entorno (GEMINI_API_KEY, ANTHROPIC_API_KEY…): se leen, nunca se escriben.

La clave nunca vuelve a la interfaz: solo se informa de si existe, dónde está y
sus 4 últimos caracteres.
"""
from __future__ import annotations

import base64
import json
import os
import threading
from pathlib import Path

from .platform_utils import IS_WINDOWS

SERVICE = "Rutinas"
_lock = threading.Lock()

ENV_FALLBACKS = {
    "gemini_api_key": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    "anthropic_api_key": ("ANTHROPIC_API_KEY",),
}


# -- DPAPI (Windows) -------------------------------------------------------------
if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    class _BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    _crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.LocalFree.argtypes = (ctypes.c_void_p,)
    _ENTROPY = b"rutinas-secret-v1"

    def _blob(data: bytes) -> _BLOB:
        buf = ctypes.create_string_buffer(data, len(data))
        return _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))

    def _dpapi(data: bytes, protect: bool) -> bytes:
        src, ent, out = _blob(data), _blob(_ENTROPY), _BLOB()
        fn = _crypt32.CryptProtectData if protect else _crypt32.CryptUnprotectData
        ok = fn(ctypes.byref(src), None, ctypes.byref(ent), None, None, 0x01, ctypes.byref(out))  # UI_FORBIDDEN
        if not ok:
            raise OSError(ctypes.get_last_error(), "DPAPI")
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            _kernel32.LocalFree(out.pbData)


def _keyring():
    if IS_WINDOWS:
        return None
    try:
        import keyring
        from keyring.backends import fail

        backend = keyring.get_keyring()
        if isinstance(backend, fail.Keyring) or "plaintext" in type(backend).__name__.lower():
            return None
        return keyring
    except Exception:
        return None


class SecretStore:
    def __init__(self, folder: Path):
        self.path = Path(folder) / "secrets.json"

    # -- archivo --------------------------------------------------------------
    def _read(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _write(self, data: dict) -> None:
        tmp = self.path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        os.replace(tmp, self.path)
        if not IS_WINDOWS:
            os.chmod(self.path, 0o600)

    # -- API ------------------------------------------------------------------
    def get(self, name: str) -> str | None:
        with _lock:
            value = self._get_stored(name)
        if value:
            return value
        for env in ENV_FALLBACKS.get(name, ()):
            if os.environ.get(env):
                return os.environ[env]
        return None

    def _get_stored(self, name: str) -> str | None:
        kr = _keyring()
        if kr is not None:
            try:
                value = kr.get_password(SERVICE, name)
                if value:
                    return value
            except Exception:
                pass
        entry = self._read().get(name)
        if not entry:
            return None
        raw = base64.b64decode(entry["v"])
        if entry.get("k") == "dpapi":
            return _dpapi(raw, protect=False).decode("utf-8") if IS_WINDOWS else None
        return raw.decode("utf-8")

    def set(self, name: str, value: str) -> str:
        """Guarda la clave y devuelve dónde quedó (dpapi | keyring | file)."""
        value = value.strip()
        with _lock:
            data = self._read()
            data.pop(name, None)
            kr = _keyring()
            if kr is not None:
                try:
                    kr.set_password(SERVICE, name, value)
                    self._write(data)
                    return "keyring"
                except Exception:
                    pass
            if IS_WINDOWS:
                data[name] = {"k": "dpapi", "v": base64.b64encode(_dpapi(value.encode("utf-8"), True)).decode()}
                where = "dpapi"
            else:
                data[name] = {"k": "file", "v": base64.b64encode(value.encode("utf-8")).decode()}
                where = "file"
            self._write(data)
            return where

    def delete(self, name: str) -> None:
        with _lock:
            kr = _keyring()
            if kr is not None:
                try:
                    kr.delete_password(SERVICE, name)
                except Exception:
                    pass
            data = self._read()
            if data.pop(name, None) is not None:
                self._write(data)

    def describe(self, name: str) -> dict:
        """Estado sin revelar la clave."""
        with _lock:
            try:
                stored = self._get_stored(name)
            except Exception:
                stored = None
            entry = self._read().get(name) or {}
        if stored:
            where = entry.get("k") or "keyring"
            return {"configured": True, "source": where, "hint": stored[-4:]}
        for env in ENV_FALLBACKS.get(name, ()):
            if os.environ.get(env):
                return {"configured": True, "source": f"env:{env}", "hint": os.environ[env][-4:]}
        return {"configured": False, "source": None, "hint": ""}
