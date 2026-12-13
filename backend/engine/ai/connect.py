"""«Conectar»: abre una ventana de terminal visible con el inicio de sesión de cada aplicación.

El inicio de sesión lo hace la propia aplicación (Claude Code o Antigravity) en el
navegador, con la cuenta del usuario: Rutinas no ve ni guarda ninguna contraseña ni
token. Rutinas solo abre la ventana y después comprueba el estado.
"""
from __future__ import annotations

import shlex
import shutil
import subprocess

from ..platform_utils import IS_WINDOWS
from . import antigravity, claude_code, codex


def login_command(provider_id: str) -> list[str] | None:
    """Orden que inicia sesión en la aplicación del motor (None si no está instalada)."""
    if provider_id == "claude":
        cli = claude_code.find_cli()
        return [cli, "auth", "login"] if cli else None
    if provider_id == "gemini":
        cli = antigravity.find_cli()
        # Antigravity pide iniciar sesión con Google al abrirse si no hay sesión.
        return [cli] if cli else None
    if provider_id == "codex":
        cli = codex.cli_command()
        return [*cli, "login"] if cli else None
    return None


# (programa, argumentos antes de la orden). Linux Mint Cinnamon usa gnome-terminal.
_LINUX_TERMINALS = [
    ("x-terminal-emulator", ["-e"]),
    ("gnome-terminal", ["--"]),
    ("mate-terminal", ["-x"]),
    ("xfce4-terminal", ["-x"]),
    ("konsole", ["-e"]),
    ("tilix", ["-e"]),
    ("xterm", ["-e"]),
]


def open_terminal(cmd: list[str], title: str) -> bool:
    """Abre `cmd` en una ventana de terminal nueva. Devuelve False si no se pudo."""
    if IS_WINDOWS:
        line = subprocess.list2cmdline(cmd)
        script = (f'title {title} & echo Sigue los pasos para conectar {title} con tu cuenta. & echo. & {line} '
                  f'& echo. & echo Listo. Vuelve a Rutinas; ya puedes cerrar esta ventana. & pause')
        try:
            subprocess.Popen(f'cmd.exe /s /c "{script}"', creationflags=subprocess.CREATE_NEW_CONSOLE,
                             close_fds=True)
            return True
        except OSError:
            return False
    shell = (f"echo 'Sigue los pasos para conectar {title} con tu cuenta.'; echo; {shlex.join(cmd)}; echo; "
             "echo 'Listo. Vuelve a Rutinas; ya puedes cerrar esta ventana.'; read -r _")
    for prog, args in _LINUX_TERMINALS:
        exe = shutil.which(prog)
        if not exe:
            continue
        try:
            subprocess.Popen([exe, *args, "sh", "-c", shell], start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            continue
    return False


def connect(provider_id: str) -> dict:
    cmd = login_command(provider_id)
    app = {"claude": "Claude Code", "gemini": "Antigravity", "codex": "Codex CLI"}[provider_id]
    if not cmd:
        return {"opened": False, "message": f"{app} no está instalado en este equipo."}
    if provider_id == "gemini":
        antigravity.forget_cache()
    opened = open_terminal(cmd, app)
    manual = " ".join(shlex.quote(c) for c in cmd) if not IS_WINDOWS else subprocess.list2cmdline(cmd)
    if opened:
        return {"opened": True, "message": f"Se abrió una ventana de {app}. Inicia sesión en el navegador que se abre."}
    return {"opened": False, "message": f"No se pudo abrir una terminal. Abre una y escribe: {manual}"}
