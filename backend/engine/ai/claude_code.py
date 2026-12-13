"""Proveedor «Claude Code»: usa la CLI `claude` en modo sin interfaz (-p).

Autenticación (en este orden):
1. Clave de API guardada en Rutinas (ANTHROPIC_API_KEY): se usa `--bare`, el modo
   mínimo pensado para scripts. Ojo: `--bare` solo admite clave de API, no la
   sesión iniciada con la cuenta de Claude.
2. Sesión ya iniciada en la CLI (`claude auth status`): sin `--bare`, pero aislada
   igualmente (sin ajustes de proyecto, sin MCP, sin guardar la sesión, solo la
   herramienta Read).

Las dos capturas se escriben en una carpeta temporal propia y Claude las lee con
la herramienta Read; la respuesta llega validada contra un JSON Schema
(`--json-schema`) en el campo `structured_output`.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from ..platform_utils import IS_WINDOWS
from .base import (RESPONSE_SCHEMA, AlignContext, Correction, ProviderError, ProviderStatus, VisionAgentProvider,
                   build_prompt, extract_json, parse_correction)
from .proc import run_cancellable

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


class ClaudeCodeProvider(VisionAgentProvider):
    id = "claude"
    label = "Claude Code"

    def __init__(self, model: str = "", api_key: str | None = None):
        self.model = (model or "").strip()
        self.api_key = api_key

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

    def compare(self, anchor_jpeg: bytes, current_jpeg: bytes, ctx: AlignContext,
                cancel: threading.Event, timeout: float) -> Correction:
        prompt = (build_prompt(ctx) + "\n\nUse the Read tool to open the two images in the current directory: "
                  "reference.jpg (REFERENCE) and current.jpg (CURRENT). Then answer.")
        payload = self._run(prompt, {"reference.jpg": anchor_jpeg, "current.jpg": current_jpeg},
                            RESPONSE_SCHEMA, cancel, timeout)
        data = payload.get("structured_output")
        if not isinstance(data, dict):
            data = extract_json(str(payload.get("result", "")))
        return parse_correction(data, ctx.allowed_keys)
