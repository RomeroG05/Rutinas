"""Proveedor «Gemini»: API multimodal de Google (generateContent) con salida JSON.

Usa solo la biblioteca estándar (urllib). La clave viaja en la cabecera
`x-goog-api-key`, nunca en la URL, para que no acabe en registros.
La llamada corre en un hilo aparte: si pulsas F10 se abandona sin esperar.
"""
from __future__ import annotations

import base64
import json
import threading
import urllib.error
import urllib.request

from .base import (RESPONSE_SCHEMA, AlignContext, Cancelled, Correction, ProviderError, ProviderStatus,
                   VisionAgentProvider, build_prompt, extract_json, parse_correction)

API = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = "gemini-2.5-flash"
KEY_HINT = "Crea una clave gratuita en https://aistudio.google.com/apikey y pégala aquí."


def _openapi(schema: dict) -> dict:
    """JSON Schema → subconjunto OpenAPI que espera `responseSchema` (tipos en mayúsculas)."""
    out: dict = {}
    for k, v in schema.items():
        if k == "type":
            out["type"] = v.upper()
        elif k == "properties":
            out["properties"] = {name: _openapi(sub) for name, sub in v.items()}
        elif k == "items":
            out["items"] = _openapi(v)
        elif k in ("required", "enum"):
            out[k] = v
    return out


class GeminiProvider(VisionAgentProvider):
    id = "gemini"
    label = "Gemini"

    def __init__(self, api_key: str | None, model: str = DEFAULT_MODEL, key_source: str | None = None):
        self.api_key = api_key
        self.model = (model or DEFAULT_MODEL).strip()
        self.key_source = key_source

    def status(self) -> ProviderStatus:
        extra = {"model": self.model}
        if not self.api_key:
            return ProviderStatus(self.id, self.label, True, False, "Falta la clave de API de Gemini. " + KEY_HINT,
                                  extra=extra)
        where = "una variable de entorno" if (self.key_source or "").startswith("env:") else "Rutinas"
        return ProviderStatus(self.id, self.label, True, True, f"Clave de API guardada en {where}, modelo {self.model}.",
                              auth="api_key", extra=extra)

    # -- HTTP -----------------------------------------------------------------
    def _request(self, url: str, body: dict | None, timeout: float) -> dict:
        if not self.api_key:
            raise ProviderError("Falta la clave de API de Gemini. " + KEY_HINT)
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method="POST" if data else "GET",
                                     headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as res:
                return json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                msg = json.loads(exc.read().decode("utf-8")).get("error", {}).get("message", "")
            except Exception:
                msg = ""
            if exc.code in (401, 403):
                raise ProviderError("Gemini rechazó la clave de API. Revísala o crea otra. " + KEY_HINT)
            if exc.code == 404:
                raise ProviderError(f"Gemini no tiene el modelo «{self.model}». Prueba con {DEFAULT_MODEL}.")
            if exc.code == 429:
                raise ProviderError("Gemini: se alcanzó el límite de uso de la clave. Espera un poco.")
            raise ProviderError(f"Gemini respondió {exc.code}: {msg[:200]}")
        except urllib.error.URLError as exc:
            raise ProviderError(f"No se pudo conectar con Gemini: {exc.reason}")
        except TimeoutError:
            raise ProviderError(f"Gemini no respondió en {int(timeout)} s.")

    def _call(self, body: dict, cancel: threading.Event | None, timeout: float) -> dict:
        """Hace la petición en otro hilo para poder abandonarla si se cancela."""
        box: dict = {}

        def work():
            try:
                box["ok"] = self._request(f"{API}/{self.model}:generateContent", body, timeout)
            except Exception as exc:
                box["err"] = exc

        t = threading.Thread(target=work, name="gemini-call", daemon=True)
        t.start()
        while t.is_alive():
            if cancel is not None and cancel.wait(0.1):
                raise Cancelled()
            t.join(0.05)
        if "err" in box:
            raise box["err"] if isinstance(box["err"], ProviderError) else ProviderError(str(box["err"]))
        return box["ok"]

    def test(self) -> str:
        self._request(f"{API}/{self.model}", None, 20)
        return f"Clave válida y modelo {self.model} disponible."

    def compare(self, anchor_jpeg: bytes, current_jpeg: bytes, ctx: AlignContext,
                cancel: threading.Event, timeout: float) -> Correction:
        data = self.ask_images(build_prompt(ctx), anchor_jpeg, current_jpeg, RESPONSE_SCHEMA, cancel, timeout)
        return parse_correction(data, ctx.allowed_keys)

    def ask_images(self, prompt, reference, current, schema, cancel, timeout) -> dict:
        def img(data: bytes) -> dict:
            return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(data).decode("ascii")}}

        body = {
            "contents": [{"role": "user", "parts": [
                {"text": prompt},
                {"text": "REFERENCE:"}, img(reference),
                {"text": "CURRENT:"}, img(current),
            ]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json",
                                 "responseSchema": _openapi(schema)},
        }
        try:
            res = self._call(body, cancel, timeout)
        except ProviderError as exc:
            if "schema" not in str(exc).lower():
                raise
            body["generationConfig"].pop("responseSchema")  # modelo sin salida estructurada: se valida aquí
            res = self._call(body, cancel, timeout)
        try:
            parts = res["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError, TypeError):
            reason = (res.get("promptFeedback") or {}).get("blockReason") or "respuesta vacía"
            raise ProviderError(f"Gemini no devolvió una propuesta ({reason}).")
        return extract_json(text)
