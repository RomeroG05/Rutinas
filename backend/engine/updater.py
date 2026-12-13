"""Buscar e instalar actualizaciones de Rutinas desde su repositorio de GitHub.

Según cómo se instaló:

- **git** (ejecutada desde el código, con `.git`): se compara con la rama `main` del
  repositorio. Actualizar = `git pull --ff-only` (solo avanza; nunca pisa cambios locales),
  instalar dependencias si cambiaron y reiniciar.
- **windows**: versión instalada con el instalador. Se mira la última versión publicada
  en Releases; actualizar = descargar `Rutinas-Setup-X.exe`, comprobar su huella SHA-256 y
  ejecutarlo en modo silencioso; al terminar se vuelve a abrir Rutinas.
- **deb**: paquete .deb en /opt/rutinas. Igual, instalando con `pkexec apt-get` (el sistema
  pide la contraseña en su propia ventana).
- **portable**: se abre la página de descarga.

Nada se instala sin que la persona pulse «Actualizar ahora».
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .platform_utils import IS_WINDOWS

REPO = "RomeroG05/Rutinas"
BRANCH = "main"
RELEASES_API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPO}/releases/latest"
USER_AGENT = "Rutinas-updater"  # genérico: no se envía nada del usuario


class UpdateError(Exception):
    """Mensaje para la persona: por qué no se pudo buscar o instalar."""


def parse_version(text: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", text or "")
    return tuple(int(n) for n in nums[:3]) + (0,) * (3 - len(nums[:3]))


def install_kind(frozen: bool, project_root: Path, exe_dir: Path | None = None) -> str:
    if not frozen:
        return "git" if (project_root / ".git").exists() and shutil.which("git") else "source"
    exe_dir = exe_dir or Path(sys.executable).parent
    if IS_WINDOWS:
        return "windows" if any(exe_dir.glob("unins*.exe")) else "portable"
    return "deb" if str(exe_dir).startswith("/opt/rutinas") else "portable"


# -- git -------------------------------------------------------------------------

def _git(root: Path, *args: str, timeout: float = 60) -> str:
    kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WINDOWS else {}
    try:
        res = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout, stdin=subprocess.DEVNULL, **kwargs)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise UpdateError(f"No se pudo ejecutar git: {exc}")
    if res.returncode != 0:
        msg = (res.stderr or res.stdout).strip().splitlines()[-1:] or ["error desconocido"]
        raise UpdateError(f"git: {msg[0][:300]}")
    return res.stdout.strip()


def check_git(root: Path, current: str) -> dict:
    _git(root, "fetch", "--quiet", "origin", BRANCH, timeout=60)
    remote = f"origin/{BRANCH}"
    behind = int(_git(root, "rev-list", "--count", f"HEAD..{remote}") or 0)
    ahead = int(_git(root, "rev-list", "--count", f"{remote}..HEAD") or 0)
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    dirty = bool(_git(root, "status", "--porcelain", "--untracked-files=no"))
    commits = []
    if behind:
        for line in _git(root, "log", "--format=%h%x09%s%x09%cI", "-n", "15", f"HEAD..{remote}").splitlines():
            sha, _, rest = line.partition("\t")
            subject, _, date = rest.partition("\t")
            commits.append({"sha": sha, "subject": subject, "date": date})
    reason = ""
    if behind and branch != BRANCH:
        reason = f"Estás en la rama «{branch}»: cambia a «{BRANCH}» para actualizar."
    elif behind and dirty:
        reason = "Tienes cambios sin guardar en el código. Guárdalos (commit) o descártalos para actualizar."
    elif behind and ahead:
        reason = f"Tu copia tiene {ahead} cambio(s) propios que no están en GitHub; actualiza a mano con git."
    return {
        "kind": "git", "current": current, "available": behind > 0, "behind": behind, "commits": commits,
        "can_apply": behind > 0 and not reason, "reason": reason,
        "head": _git(root, "rev-parse", "--short", "HEAD"),
    }


def apply_git(root: Path) -> str:
    old = _git(root, "rev-parse", "HEAD")
    _git(root, "pull", "--ff-only", "origin", BRANCH, timeout=180)
    changed = _git(root, "diff", "--name-only", old, "HEAD").splitlines()
    if "requirements.txt" in changed:
        kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WINDOWS else {}
        res = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", str(root / "requirements.txt")],
                             cwd=root, capture_output=True, text=True, timeout=900, **kwargs)
        if res.returncode != 0:
            raise UpdateError("El código se actualizó, pero no se pudieron instalar las dependencias: "
                              + (res.stderr or res.stdout).strip()[-300:])
    return f"Actualizado a {_git(root, 'rev-parse', '--short', 'HEAD')} ({len(changed)} archivos)."


# -- versiones publicadas (Releases) ------------------------------------------------

def _http_json(url: str, timeout: float = 15) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.loads(res.read().decode("utf-8"))
    except Exception as exc:
        raise UpdateError(f"No se pudo consultar GitHub: {exc}")


def _asset_for(kind: str, assets: list[dict]) -> dict | None:
    for a in assets:
        name = a.get("name", "")
        if kind == "windows" and name.startswith("Rutinas-Setup-") and name.endswith(".exe"):
            return a
        if kind == "deb" and name.endswith("_amd64.deb"):
            return a
    return None


def check_release(kind: str, current: str) -> dict:
    data = _http_json(RELEASES_API)
    latest = str(data.get("tag_name") or "").lstrip("v")
    available = bool(latest) and parse_version(latest) > parse_version(current)
    asset = _asset_for(kind, data.get("assets") or [])
    info = {
        "kind": kind, "current": current, "latest": latest, "available": available,
        "notes": (data.get("body") or "")[:4000], "page": data.get("html_url") or RELEASES_PAGE,
        "can_apply": False, "reason": "",
    }
    if asset:
        info["asset"] = {"name": asset["name"], "size": asset.get("size", 0),
                         "url": asset.get("browser_download_url", ""), "digest": asset.get("digest") or ""}
    if available:
        if kind in ("windows", "deb") and asset:
            info["can_apply"] = True
        elif kind in ("windows", "deb"):
            info["reason"] = "Esta versión no trae instalador para tu sistema. Descárgala desde la página."
        else:
            info["reason"] = "Versión portable: descarga la nueva desde la página y sustituye la carpeta."
    return info


def download(asset: dict, dest_dir: Path, progress=None) -> Path:
    url = asset.get("url", "")
    if not url.startswith(f"https://github.com/{REPO}/releases/download/"):
        raise UpdateError("El archivo de la actualización no viene del repositorio de Rutinas.")
    dest = dest_dir / Path(asset["name"]).name
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    sha = hashlib.sha256()
    done = 0
    try:
        with urllib.request.urlopen(req, timeout=60) as res, open(dest, "wb") as fh:
            while True:
                chunk = res.read(1 << 16)
                if not chunk:
                    break
                fh.write(chunk)
                sha.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, asset.get("size") or 0)
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise UpdateError(f"No se pudo descargar la actualización: {exc}")
    if asset.get("size") and done != asset["size"]:
        dest.unlink(missing_ok=True)
        raise UpdateError("La descarga llegó incompleta. Vuelve a intentarlo.")
    digest = asset.get("digest") or ""
    if digest.startswith("sha256:") and digest[7:].lower() != sha.hexdigest():
        dest.unlink(missing_ok=True)
        raise UpdateError("La descarga no coincide con la huella publicada en GitHub; no se instala.")
    return dest


# -- reinicio ----------------------------------------------------------------------

@dataclass
class Relaunch:
    """Lo que hay que lanzar justo antes de cerrar Rutinas."""
    cmd: list[str] | str
    env: dict = field(default_factory=dict)
    console: bool = False
    shell: bool = False


def relaunch_source(root: Path, port: int) -> Relaunch:
    env = {"RUTINAS_PORT": str(port), "RUTINAS_WAIT_FREE": str(port), "RUTINAS_NO_BROWSER": "1"}
    return Relaunch([sys.executable, str(root / "run.py")], env=env, console=IS_WINDOWS)


def relaunch_windows_installer(setup: Path, exe: Path) -> Relaunch:
    # Espera a que Rutinas se cierre, instala en silencio (con barra de progreso) y vuelve a abrirla.
    script = (f'timeout /t 2 /nobreak >nul & "{setup}" /SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS '
              f'& start "" "{exe}"')
    return Relaunch(f'cmd.exe /s /c "{script}"', shell=False)


def relaunch_deb(deb: Path) -> Relaunch:
    if shutil.which("pkexec"):
        script = f'sleep 2; pkexec apt-get install -y "{deb}" && exec /usr/bin/rutinas'
        return Relaunch(["sh", "-c", script])
    return Relaunch(["xdg-open", str(deb)])  # el centro de software lo instala


def spawn(r: Relaunch) -> None:
    env = {**os.environ, **r.env}
    if IS_WINDOWS:
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | (
            subprocess.CREATE_NEW_CONSOLE if r.console else subprocess.CREATE_NO_WINDOW)
        subprocess.Popen(r.cmd, env=env, creationflags=flags, close_fds=True)
    else:
        subprocess.Popen(r.cmd, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait_port_free(port: int, host: str = "127.0.0.1", timeout: float = 20) -> None:
    """Para el reinicio: espera a que la copia anterior suelte el puerto."""
    import socket

    end = time.monotonic() + timeout
    while time.monotonic() < end:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, port))
                return
            except OSError:
                time.sleep(0.3)


def temp_dir() -> Path:
    d = Path(tempfile.gettempdir()) / "rutinas-update"
    d.mkdir(exist_ok=True)
    return d
