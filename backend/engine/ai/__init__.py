"""Motores de visión intercambiables para el retorno automático al punto de origen.

`make_provider(id, ...)` crea el proveedor en cada uso, así que cambiar de motor
en la interfaz surte efecto en la siguiente reproducción sin reiniciar nada.
"""
from __future__ import annotations

from .base import (AlignContext, Cancelled, Correction, ProviderError, ProviderStatus, VisionAgentProvider,
                   parse_correction)
from .antigravity import AntigravityProvider, GeminiAuto
from .claude_code import ClaudeCodeProvider
from .codex import CodexProvider
from .gemini import DEFAULT_MODEL as GEMINI_DEFAULT_MODEL
from .gemini import GeminiProvider

PROVIDERS = ("claude", "gemini", "codex")
LABELS = {"claude": "Claude Code", "gemini": "Gemini", "codex": "Codex"}


def make_provider(provider_id: str, *, claude_model: str = "", gemini_model: str = "", gemini_app_model: str = "",
                  secrets=None) -> VisionAgentProvider:
    """secrets: SecretStore (o cualquier objeto con get/describe).

    «Gemini» usa primero la aplicación Antigravity (cuenta de Google, sin clave) y,
    si no hay sesión, la clave de API guardada."""
    if provider_id == "gemini":
        desc = secrets.describe("gemini_api_key") if secrets else {}
        api = GeminiProvider(secrets.get("gemini_api_key") if secrets else None,
                             gemini_model or GEMINI_DEFAULT_MODEL, desc.get("source"))
        return GeminiAuto(AntigravityProvider(gemini_app_model), api)
    if provider_id == "claude":
        return ClaudeCodeProvider(claude_model, secrets.get("anthropic_api_key") if secrets else None)
    if provider_id == "codex":
        return CodexProvider()
    raise ProviderError(f"Motor de IA desconocido: {provider_id!r}")


__all__ = ["AntigravityProvider", "GeminiAuto", "AlignContext", "Cancelled", "ClaudeCodeProvider", "Correction", "GeminiProvider", "LABELS",
           "PROVIDERS", "ProviderError", "ProviderStatus", "VisionAgentProvider", "make_provider",
           "parse_correction"]
