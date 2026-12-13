"""Proveedor «Claude Code»: usa la CLI `claude` en modo sin interfaz (-p).

Autenticación (en este orden):
1. Clave de API guardada en Rutinas (ANTHROPIC_API_KEY): se usa `--bare`, el modo
   mínimo pensado para scripts. Ojo: `--bare` solo admite clave de API, no la
   sesión iniciada con la cuenta de Claude.
2. Sesión ya iniciada en la CLI (`claude auth status`): sin `--bare`, pero aislada
   igualmente (sin ajustes de proyecto, sin MCP, sin guardar la sesión, solo la
   herramienta Read).

Velocidad (lo que más pesa en el retorno al inicio):
- **Sesión abierta**: `warm()` arranca la CLI al empezar la reproducción, en modo
  `--input-format stream-json`; cada intento es un mensaje más en la misma sesión, sin
  volver a arrancar el programa (~1,5 s menos por intento).
- **Imágenes dentro del mensaje** (base64): sin herramienta Read, un solo turno del modelo.
- **Sin --json-schema**: el esquema añade un turno extra; se pide el JSON en el texto y se
  valida aquí con `parse_correction`.
- **Sonnet con esfuerzo bajo** por defecto: ~3 s por intento y acierta la dirección
  (Haiku, en pruebas, se equivocaba de sentido al girar).

Si la CLI no admite la sesión (versión antigua), se vuelve al modo de una llamada por
intento: capturas en una carpeta temporal, leídas con Read.
"""
from __future__ import annotations

import base64
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from ..platform_utils import IS_WINDOWS
from .base import (RESPONSE_SCHEMA, AlignContext, Cancelled, Correction, ProviderError, ProviderStatus,
                   VisionAgentProvider, build_prompt, extract_json, parse_correction)
from .proc import _kill_tree, run_cancellable

FAST_MODEL = "sonnet"   # por defecto para el retorno: rápido y fiable con imágenes
MAX_SESSION_TURNS = 12  # luego se abre otra sesión para que el contexto no crezca sin fin

INSTALL_URL = "https://claude.com/claude-code"
INSTALL_HINT = "Instala la aplicación Claude Code y pulsa «Conectar»."


def find_cli() -> str | None:
    found = shutil.which("claude")
    if found:
        return found
    home = Path.home()
    for cand in (home / ".local" / "bin" / ("claude.exe" if IS_WINDOWS else "claude"),
                 home / ".claude" / "local" / ("claude.exe" if IS_WINDOWS else "claude")):
        if cand.exists():
            return str(cand)
    return None


class _Session:
    """Un proceso `claude -p` en modo stream-json que atiende varios mensajes seguidos."""

    def __init__(self, cmd: list[str], env: dict):
        kwargs: dict = {}
        if IS_WINDOWS:
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True
        self.cwd = tempfile.mkdtemp(prefix="rutinas-ai-")
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                         text=True, encoding="utf-8", errors="replace", cwd=self.cwd, env=env,
                                         **kwargs)
        except OSError:
            shutil.rmtree(self.cwd, ignore_errors=True)
            raise
        self.lines: queue.Queue = queue.Queue()
        self.err: list[str] = []
        self.turns = 0
        self.answered = False
        threading.Thread(target=self._pump, args=(self.proc.stdout, self.lines), daemon=True).start()
        threading.Thread(target=self._drain_err, daemon=True).start()

    @staticmethod
    def _pump(stream, q: queue.Queue) -> None:
        for line in stream:
            q.put(line)
        q.put(None)

    def _drain_err(self) -> None:
        for line in self.proc.stderr:
            self.err = (self.err + [line.strip()])[-5:]

    def alive(self) -> bool:
        return self.proc.poll() is None

    def ask(self, content: list[dict], cancel: threading.Event | None, timeout: float) -> dict:
        msg = {"type": "user", "message": {"role": "user", "content": content}}
        try:
            self.proc.stdin.write(json.dumps(msg) + "\n")
            self.proc.stdin.flush()
        except OSError:
            raise ProviderError("Claude Code se cerró. " + " ".join(self.err)[-300:])
        deadline = time.monotonic() + timeout
        while True:
            if cancel is not None and cancel.is_set():
                self.close()
                raise Cancelled()
            if time.monotonic() > deadline:
                self.close()
                raise ProviderError(f"Claude Code no respondió en {timeout:.0f} s.")
            try:
                line = self.lines.get(timeout=0.05)
            except queue.Empty:
                continue
            if line is None:
                raise ProviderError("Claude Code se cerró. " + " ".join(self.err)[-300:])
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") == "result":
                self.turns += 1
                self.answered = True
                return ev

    def close(self) -> None:
        if self.alive():
            try:
                self.proc.stdin.close()  # fin de la entrada: la CLI termina sola
                self.proc.wait(timeout=1.5)
            except Exception:
                pass
        if self.alive():
            _kill_tree(self.proc)
            try:
                self.proc.wait(timeout=3)  # Windows no deja borrar la carpeta mientras se usa
            except Exception:
                pass
        shutil.rmtree(self.cwd, ignore_errors=True)


class ClaudeCodeProvider(VisionAgentProvider):
    id = "claude"
    label = "Claude Code"

    def __init__(self, model: str = "", api_key: str | None = None):
        self.model = (model or "").strip()
        self.api_key = api_key
        self._session: _Session | None = None
        self._lock = threading.Lock()
        self._stream_ok = True  # False si esta CLI no admite la sesión: una llamada por intento

    # -- estado -----------------------------------------------------------------
    def _quick(self, cli: str, *args: str) -> str:
        kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WINDOWS else {}
        res = subprocess.run([cli, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                             timeout=15, **kwargs)
        return res.stdout.strip()

    def status(self) -> ProviderStatus:
        cli = find_cli()
        if not cli:
            return ProviderStatus(self.id, self.label, False, False, "No se encontró Claude Code en este equipo. " + INSTALL_HINT,
                                  extra={"app": "Claude Code", "install_url": INSTALL_URL, "can_connect": False})
        try:
            version = self._quick(cli, "--version").split()[0]
        except Exception:
            version = "?"
        extra = {"version": version, "model": self.model, "app": "Claude Code", "install_url": INSTALL_URL,
                 "can_connect": True}
        if self.api_key:
            return ProviderStatus(self.id, self.label, True, True, f"Claude Code {version} con una clave de API.",
                                  auth="api_key", extra=extra)
        try:
            info = json.loads(self._quick(cli, "auth", "status", "--json") or "{}")
        except Exception:
            info = {}
        if info.get("loggedIn"):
            method = {"claude.ai": "tu cuenta de Claude"}.get(info.get("authMethod"), info.get("authMethod") or "tu cuenta")
            if info.get("email"):
                extra["account"] = info["email"]
            if info.get("subscriptionType"):
                extra["plan"] = info["subscriptionType"]
            return ProviderStatus(self.id, self.label, True, True, f"Conectado con {method} (Claude Code {version}).",
                                  auth="session", extra=extra)
        return ProviderStatus(self.id, self.label, True, False,
                              f"Claude Code {version} está instalado, pero sin sesión. Pulsa «Conectar».", extra=extra)

    # -- llamadas -------------------------------------------------------------
    def _command(self, cli: str, schema: dict | None) -> tuple[list[str], dict]:
        cmd = [cli, "-p", "--output-format", "json", "--tools", "Read", "--allowedTools", "Read",
               "--no-session-persistence", "--strict-mcp-config", "--setting-sources", ""]
        if schema is not None:
            cmd += ["--json-schema", json.dumps(schema, separators=(",", ":"))]
        if self.model:
            cmd += ["--model", self.model]
        env = dict(os.environ)
        if self.api_key:
            cmd.append("--bare")
            env["ANTHROPIC_API_KEY"] = self.api_key
        return cmd, env

    def _run(self, prompt: str, files: dict[str, bytes], schema: dict | None, cancel, timeout: float) -> dict:
        cli = find_cli()
        if not cli:
            raise ProviderError("No se encontró Claude Code. " + INSTALL_HINT)
        # Un .cmd/.bat de npm pasa los argumentos por cmd.exe, que estropea las comillas del
        # JSON Schema: en ese caso el formato se pide solo en el texto y se valida aquí.
        if IS_WINDOWS and cli.lower().endswith((".cmd", ".bat")):
            schema = None
        cmd, env = self._command(cli, schema)
        with tempfile.TemporaryDirectory(prefix="rutinas-ai-") as tmp:
            for name, data in files.items():
                Path(tmp, name).write_bytes(data)
            code, out, err = run_cancellable(cmd, prompt, timeout, cancel, cwd=tmp, env=env)
        try:
            payload = json.loads(out)
        except ValueError:
            detail = (err or out).strip().splitlines()[-1:] or ["sin respuesta"]
            raise ProviderError(f"Claude Code falló: {detail[0][:300]}")
        if payload.get("is_error") or payload.get("subtype") not in (None, "success"):
            raise ProviderError(f"Claude Code: {str(payload.get('result') or payload.get('subtype'))[:300]}")
        return payload

    def test(self) -> str:
        payload = self._run("Answer only with the word OK.", {}, None, None, 90)
        return f"Respuesta recibida ({payload.get('duration_ms', 0) / 1000:.1f} s)."

    def ask_images(self, prompt, reference, current, schema, cancel, timeout) -> dict:
        prompt += ("\nOpen reference.jpg (REFERENCE) and current.jpg (CURRENT) with Read. "
                   "Return the JSON object only.")
        payload = self._run(prompt, {"reference.jpg": reference, "current.jpg": current}, schema, cancel, timeout)
        data = payload.get("structured_output")
        return data if isinstance(data, dict) else extract_json(str(payload.get("result", "")))

    # -- sesión abierta (rápida) ----------------------------------------------
    def _session_command(self, cli: str) -> tuple[list[str], dict]:
        cmd = [cli, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
               "--tools", "", "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "",
               "--model", self.model or FAST_MODEL, "--effort", "low"]
        env = dict(os.environ)
        if self.api_key:
            cmd.append("--bare")
            env["ANTHROPIC_API_KEY"] = self.api_key
        return cmd, env

    def _open(self) -> _Session:
        if self._session is None or not self._session.alive() or self._session.turns >= MAX_SESSION_TURNS:
            if self._session is not None:
                self._session.close()
            cli = find_cli()
            if not cli:
                raise ProviderError("No se encontró Claude Code. " + INSTALL_HINT)
            try:
                self._session = _Session(*self._session_command(cli))
            except OSError as exc:
                raise ProviderError(f"No se pudo abrir Claude Code: {exc}")
        return self._session

    def warm(self) -> None:
        """Arranca la CLI ya: cuando llegue el primer intento estará lista."""
        if not self._stream_ok:
            return
        with self._lock:
            try:
                self._open()
            except Exception:
                self._stream_ok = False

    def close(self) -> None:
        with self._lock:
            if self._session is not None:
                self._session.close()
                self._session = None

    def _compare_session(self, anchor_jpeg: bytes, current_jpeg: bytes, ctx: AlignContext,
                         cancel, timeout: float) -> Correction:
        prompt = (build_prompt(ctx) + "\n\nImage 1 is the REFERENCE, image 2 is CURRENT. "
                  "Reply with the JSON object only, no other text.")

        def img(data: bytes) -> dict:
            return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                "data": base64.b64encode(data).decode("ascii")}}

        with self._lock:
            session = None
            try:
                session = self._open()
                ev = session.ask([{"type": "text", "text": prompt}, img(anchor_jpeg), img(current_jpeg)],
                                 cancel, timeout)
            except ProviderError:
                if session is None or not session.answered:
                    # Nunca llegó a responder: esta CLI no admite la sesión. Modo de una llamada.
                    if session is not None:
                        session.close()
                    self._session = None
                    self._stream_ok = False
                raise
        if ev.get("is_error") or ev.get("subtype") not in (None, "success"):
            raise ProviderError(f"Claude Code: {str(ev.get('result') or ev.get('subtype'))[:300]}")
        return parse_correction(extract_json(str(ev.get("result", ""))), ctx.allowed_keys)

    def compare(self, anchor_jpeg: bytes, current_jpeg: bytes, ctx: AlignContext,
                cancel: threading.Event, timeout: float) -> Correction:
        if self._stream_ok:
            try:
                return self._compare_session(anchor_jpeg, current_jpeg, ctx, cancel, timeout)
            except ProviderError:
                if self._stream_ok:
                    raise
                # La sesión no funciona con esta versión de Claude Code: modo de una llamada por intento.
        return self._compare_files(anchor_jpeg, current_jpeg, ctx, cancel, timeout)

    def _compare_files(self, anchor_jpeg: bytes, current_jpeg: bytes, ctx: AlignContext,
                       cancel: threading.Event, timeout: float) -> Correction:
        prompt = (build_prompt(ctx) + "\n\nUse the Read tool to open the two images in the current directory: "
                  "reference.jpg (REFERENCE) and current.jpg (CURRENT). Then answer.")
        payload = self._run(prompt, {"reference.jpg": anchor_jpeg, "current.jpg": current_jpeg},
                            RESPONSE_SCHEMA, cancel, timeout)
        data = payload.get("structured_output")
        if not isinstance(data, dict):
            data = extract_json(str(payload.get("result", "")))
        return parse_correction(data, ctx.allowed_keys)
