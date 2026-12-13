"""Detección del sistema operativo, sesión gráfica y disponibilidad del motor."""
from __future__ import annotations

import os
import platform
import sys

IS_WINDOWS = sys.platform == "win32"
IS_LINUX = sys.platform.startswith("linux")

_dpi_done = False


def enable_dpi_awareness() -> None:
    """En Windows, trabaja en píxeles físicos reales.

    Sin esto, con escalado de pantalla (125 %, 150 %...) Windows "miente" sobre
    las coordenadas y los clics caerían en el sitio equivocado. Debe llamarse
    antes de crear cualquier listener o controlador de pynput.
    """
    global _dpi_done
    if _dpi_done or not IS_WINDOWS:
        return
    _dpi_done = True
    import ctypes

    try:  # Windows 10 1703+: per-monitor v2
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:  # Windows 8.1+
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def platform_key() -> str:
    if IS_WINDOWS:
        return "windows"
    if IS_LINUX:
        return "linux"
    return sys.platform


def _linux_distro() -> str:
    try:
        with open("/etc/os-release", encoding="utf-8") as fh:
            data = dict(
                line.rstrip().split("=", 1) for line in fh if "=" in line
            )
        return data.get("PRETTY_NAME", "Linux").strip('"')
    except OSError:
        return "Linux"


def display_server() -> str | None:
    if not IS_LINUX:
        return None
    session = (os.environ.get("XDG_SESSION_TYPE") or "").lower()
    if session in ("wayland", "x11"):
        return session
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "none"


_engine_error: str | None = None
_engine_checked = False


def engine_error() -> str | None:
    """Intenta cargar pynput una vez; devuelve el error legible si falla."""
    global _engine_error, _engine_checked
    if _engine_checked:
        return _engine_error
    _engine_checked = True
    try:
        import pynput  # noqa: F401
        from pynput import keyboard, mouse  # noqa: F401
    except Exception as exc:  # pragma: no cover - depende del sistema
        _engine_error = str(exc) or exc.__class__.__name__
    return _engine_error


def input_info() -> dict:
    """Cómo se envían el teclado y el ratón al reproducir (para Ajustes)."""
    if IS_WINDOWS:
        return {"method": "sendinput", "uinput": None}
    if IS_LINUX:
        from .linux_input import uinput_status

        st = uinput_status()
        return {"method": "uinput" if st["writable"] else "xtest", "uinput": st}
    return {"method": "none", "uinput": None}


def system_info() -> dict:
    warnings: list[dict] = []
    ds = display_server()
    if IS_WINDOWS:
        label = f"Windows {platform.release()}"
    elif IS_LINUX:
        label = _linux_distro()
    else:
        label = platform.system()
        warnings.append({
            "level": "error",
            "code": "unsupported_os",
            "title": "Sistema no soportado",
            "text": "Rutinas está pensada para Windows y Linux (Ubuntu, Linux Mint, Debian).",
        })

    if ds == "wayland":
        warnings.append({
            "level": "error",
            "code": "wayland",
            "title": "Tu sesión usa Wayland",
            "text": (
                "Wayland no permite que ninguna aplicación grabe ni repita clics en todo el escritorio. "
                "Cierra sesión y, en la pantalla de inicio, elige la sesión «Ubuntu on Xorg» "
                "(icono de engranaje abajo a la derecha). Linux Mint ya usa Xorg por defecto."
            ),
        })
    elif ds == "none":
        warnings.append({
            "level": "error",
            "code": "no_display",
            "title": "No se encontró la pantalla",
            "text": "Inicia Rutinas desde tu escritorio (no por SSH ni como servicio) para que pueda ver el ratón y el teclado.",
        })

    err = engine_error() if ds != "none" else None
    if err:
        warnings.append({
            "level": "error",
            "code": "engine",
            "title": "No se pudo activar el control del ratón y teclado",
            "text": f"Detalle técnico: {err}",
        })

    return {
        "input": input_info(),
        "os": platform_key(),
        "os_label": label,
        "display_server": ds,
        "engine_ready": not err and ds not in ("none",),
        "python": platform.python_version(),
        "warnings": warnings,
    }
