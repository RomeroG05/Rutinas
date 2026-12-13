"""Gemini a través de la aplicación Antigravity (`agy`), con la cuenta de Google del usuario.

Igual que Claude Code: no hace falta clave de API. La CLI se ejecuta sin interfaz
(`agy -p=… --output-format json --json-schema …`) dentro de una carpeta temporal con
las dos capturas; la respuesta validada llega en `structured_output`.

`GeminiAuto` es el motor «Gemini» que ve la interfaz: usa la aplicación si hay sesión
y, si no, la clave de API guardada (si la hay).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from ..platform_utils import IS_WINDOWS
from .base import (RESPONSE_SCHEMA, AlignContext, Correction, ProviderError, ProviderStatus, VisionAgentProvider,
                   build_prompt, extract_json, parse_correction)
from .proc import run_cancellable

INSTALL_URL = "https://antigravity.google"
_EXE = "agy.exe" if IS_WINDOWS else "agy"


def find_cli() -> str | None:
    found = shutil.which("agy")
    if found:
        return found
    home = Path.home()
    cands = [home / ".local" / "bin" / _EXE, home / ".gemini" / "antigravity-cli" / "bin" / _EXE]
    if IS_WINDOWS and os.environ.get("LOCALAPPDATA"):
        cands.insert(0, Path(os.environ["LOCALAPPDATA"]) / "agy" / "bin" / _EXE)
    return next((str(c) for c in cands if c.exists()), None)


# `agy models` necesita red (~2-4 s): su resultado se guarda un rato.
_cache: dict[str, tuple[float, object]] = {}
_cache_lock = threading.Lock()
CACHE_SECONDS = 120


def _cached(key: str, fn):
    with _cache_lock:
        hit = _cache.get(key)
        if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
            return hit[1]
    value = fn()
    if value:  # «sin sesión» no se guarda: tras «Conectar» se nota en la siguiente consulta
        with _cache_lock:
            _cache[key] = (time.monotonic(), value)
    return value


def forget_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _quick(cli: str, *args: str, timeout: float = 30) -> tuple[int, str]:
    kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WINDOWS else {}
    try:
        res = subprocess.run([cli, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                             timeout=timeout, stdin=subprocess.DEVNULL, **kwargs)
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""
    return res.returncode, (res.stdout or "") + (res.stderr or "")


def parse_models(text: str) -> list[dict]:
    """Líneas «id<TAB>nombre» de `agy models`."""
    out = []
    for line in text.splitlines():
        if "\t" in line:
            mid, _, name = line.partition("\t")
            mid = mid.strip()
            if mid and " " not in mid:
                out.append({"id": mid, "name": name.strip() or mid})
    return out


class AntigravityProvider(VisionAgentProvider):
    id = "gemini"
    label = "Gemini"

    def __init__(self, model: str = ""):
        self.model = (model or "").strip()

    def models(self) -> list[dict]:
        cli = find_cli()
        if not cli:
            return []
        return _cached(f"models:{cli}", lambda: parse_models(_quick(cli, "models")[1]))

    def _version(self, cli: str) -> str:
        return _cached(f"version:{cli}", lambda: (_quick(cli, "--version", timeout=15)[1].strip().split() or ["?"])[0])

    def status(self) -> ProviderStatus:
        cli = find_cli()
        if not cli:
            return ProviderStatus(self.id, self.label, False, False,
                                  "Instala la aplicación Antigravity de Google para usar Gemini con tu cuenta.",
                                  extra={"app": "Antigravity", "install_url": INSTALL_URL, "can_connect": False})
        version = self._version(cli)
        models = self.models()
        extra = {"app": "Antigravity", "version": version, "models": models, "model": self.model,
                 "can_connect": True, "install_url": INSTALL_URL}
        if models:
            return ProviderStatus(self.id, self.label, True, True,
                                  f"Conectado con tu cuenta de Google (Antigravity {version}).", auth="app", extra=extra)
        return ProviderStatus(self.id, self.label, True, False,
                              f"Antigravity {version} está instalado, pero sin sesión. Pulsa «Conectar».", extra=extra)

    def _pick_model(self) -> str:
        if self.model:
            return self.model
        # Por defecto, el más rápido de la familia: cada intento de alineación tarda menos.
        ids = [m["id"] for m in self.models()]
        return next((m for m in ids if m.endswith("-low")), "")

    def _command(self, cli: str, prompt: str, schema: dict | None, timeout: float) -> list[str]:
        cmd = [cli, "--output-format", "json", "--sandbox", "--disable-slash-commands",
               "--print-timeout", f"{max(int(timeout), 10)}s"]
        if schema is not None:
            cmd += ["--json-schema", json.dumps(schema, separators=(",", ":"))]
        model = self._pick_model()
        if model:
            cmd += ["--model", model]
        # -p toma el valor pegado: si no, se llevaría el siguiente argumento como texto.
        cmd.append("-p=" + prompt)
        return cmd

    def _run(self, prompt: str, files: dict[str, bytes], schema: dict | None, cancel, timeout: float) -> dict:
        cli = find_cli()
        if not cli:
            raise ProviderError("No se encontró Antigravity. Instálalo desde " + INSTALL_URL)
        with tempfile.TemporaryDirectory(prefix="rutinas-ai-") as tmp:
            for name, data in files.items():
                Path(tmp, name).write_bytes(data)
            code, out, err = run_cancellable(self._command(cli, prompt, schema, timeout), "", timeout + 15,
                                             cancel, cwd=tmp)
        try:
            payload = json.loads(out)
        except ValueError:
            detail = (err or out).strip().splitlines()[-1:] or ["sin respuesta"]
            raise ProviderError(f"Antigravity falló: {detail[0][:300]}")
        if str(payload.get("status", "SUCCESS")).upper() != "SUCCESS":
            raise ProviderError(f"Antigravity: {str(payload.get('response') or payload.get('status'))[:300]}")
        return payload

    def test(self) -> str:
        payload = self._run("Answer only with the word OK.", {}, None, None, 90)
        return f"Respuesta recibida ({float(payload.get('duration_seconds') or 0):.1f} s)."

    def compare(self, anchor_jpeg: bytes, current_jpeg: bytes, ctx: AlignContext,
                cancel: threading.Event, timeout: float) -> Correction:
        data = self.ask_images(build_prompt(ctx), anchor_jpeg, current_jpeg, RESPONSE_SCHEMA, cancel, timeout)
        return parse_correction(data, ctx.allowed_keys)

    def ask_images(self, prompt, reference, current, schema, cancel, timeout) -> dict:
        prompt += ("\n\nOpen and look at the two images in the current directory: "
                  "reference.jpg (REFERENCE) and current.jpg (CURRENT). Do not run commands or edit files. "
                  "Then answer.")
        payload = self._run(prompt, {"reference.jpg": reference, "current.jpg": current}, schema, cancel, timeout)
        data = payload.get("structured_output")
        if not isinstance(data, dict):
            data = extract_json(str(payload.get("response", "")))
        return data


class GeminiAuto(VisionAgentProvider):
    """«Gemini»: la aplicación Antigravity si hay sesión; si no, la clave de API."""

    id = "gemini"
    label = "Gemini"

    def __init__(self, app: AntigravityProvider, api: VisionAgentProvider):
        self.app = app
        self.api = api
        self._chosen: VisionAgentProvider | None = None

    def _pick(self) -> VisionAgentProvider:
        if self._chosen is None:
            app = self.app.status()
            if app.configured:
                self._chosen = self.app
            elif self.api.status().configured:
                self._chosen = self.api
            else:
                self._chosen = self.app
        return self._chosen

    def status(self) -> ProviderStatus:
        app = self.app.status()
        if app.configured:
            self._chosen = self.app
            return app
        api = self.api.status()
        if api.configured:
            self._chosen = self.api
            # La interfaz sigue ofreciendo «Conectar» con la aplicación.
            api.extra = {**app.extra, **api.extra, "app": "Antigravity"}
            return api
        return app

    def test(self) -> str:
        return self._pick().test()

    def compare(self, anchor_jpeg, current_jpeg, ctx, cancel, timeout) -> Correction:
        return self._pick().compare(anchor_jpeg, current_jpeg, ctx, cancel, timeout)

    def ask_images(self, prompt, reference, current, schema, cancel, timeout) -> dict:
        return self._pick().ask_images(prompt, reference, current, schema, cancel, timeout)

    def warm(self) -> None:
        self._pick().warm()

    def close(self) -> None:
        self.app.close()
        self.api.close()
