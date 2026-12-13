"""Ejecuta un programa externo sin bloquear y pudiendo cancelarlo (F10) a mitad."""
from __future__ import annotations

import os
import signal
import subprocess
import threading
import time

from ..platform_utils import IS_WINDOWS
from .base import Cancelled, ProviderError


def _kill_tree(proc: subprocess.Popen) -> None:
    try:
        if IS_WINDOWS:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=subprocess.CREATE_NO_WINDOW, check=True, timeout=4)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def run_cancellable(cmd: list[str], stdin_text: str, timeout: float, cancel: threading.Event | None,
                    cwd: str | None = None, env: dict | None = None) -> tuple[int, str, str]:
    """Devuelve (código, stdout, stderr). Lanza Cancelled o ProviderError (tiempo agotado)."""
    kwargs: dict = {}
    if IS_WINDOWS:
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            cwd=cwd, env=env, text=True, encoding="utf-8", errors="replace", **kwargs)
    result: dict = {}

    def talk():
        try:
            result["out"], result["err"] = proc.communicate(stdin_text)
        except Exception as exc:  # pragma: no cover
            result["exc"] = exc

    worker = threading.Thread(target=talk, daemon=True)
    worker.start()
    deadline = time.monotonic() + timeout
    while worker.is_alive():
        if cancel is not None and cancel.is_set():
            _kill_tree(proc)
            worker.join(2)
            raise Cancelled()
        if time.monotonic() > deadline:
            _kill_tree(proc)
            worker.join(2)
            raise ProviderError(f"La IA no respondió en {int(timeout)} s.")
        worker.join(0.1)
    if "exc" in result:
        raise ProviderError(str(result["exc"]))
    return proc.returncode, result.get("out", ""), result.get("err", "")
