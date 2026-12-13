"""Motores de visión intercambiables para el retorno automático al punto de origen.

`make_provider(id, ...)` crea el proveedor en cada uso, así que cambiar de motor
en la interfaz surte efecto en la siguiente reproducción sin reiniciar nada.
"""
from __future__ import annotations

from .base import (AlignContext, Cancelled, Correction, ProviderError, ProviderStatus, VisionAgentProvider,
                   parse_correction)
from .claude_code import ClaudeCodeProvider
from .gemini import DEFAULT_MODEL as GEMINI_DEFAULT_MODEL
from .gemini import GeminiProvider

PROVIDERS = ("claude", "gemini")
LABELS = {"claude": "Claude Code", "gemini": "Gemini"}


def make_provider(provider_id: str, *, claude_model: str = "", gemini_model: str = "",
                  secrets=None) -> VisionAgentProvider:
    """secrets: SecretStore (o cualquier objeto con get/describe)."""
    if provider_id == "gemini":
        desc = secrets.describe("gemini_api_key") if secrets else {}
        return GeminiProvider(secrets.get("gemini_api_key") if secrets else None,
                              gemini_model or GEMINI_DEFAULT_MODEL, desc.get("source"))
    if provider_id == "claude":
        return ClaudeCodeProvider(claude_model, secrets.get("anthropic_api_key") if secrets else None)
    raise ProviderError(f"Motor de IA desconocido: {provider_id!r}")


__all__ = ["AlignContext", "Cancelled", "ClaudeCodeProvider", "Correction", "GeminiProvider", "LABELS",
           "PROVIDERS", "ProviderError", "ProviderStatus", "VisionAgentProvider", "make_provider",
           "parse_correction"]
