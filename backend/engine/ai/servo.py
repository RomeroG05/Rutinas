"""Retorno automático al punto de origen (visual servoing en bucle cerrado).

    capturar → comparar con la referencia (IA) → ejecutar micro-acciones → repetir

hasta que la IA confirme que coincide, se agoten los intentos o el tiempo, o se
pulse la tecla de parada. Las acciones pasan por un ejecutor (`ActionOutput`),
así que el bucle no sabe nada de Windows, X11 ni uinput.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Protocol

from .base import AlignContext, Cancelled, Correction, ProviderError, VisionAgentProvider

log = logging.getLogger("engine")

MATCH_CONFIDENCE = 0.6
SETTLE = 0.35        # s: dejar que el juego termine de mover la cámara antes de la siguiente captura
LOOK_CHUNK = 40      # cuentas por envío: giros suaves, como un ratón de verdad
LOOK_INTERVAL = 0.004


class ActionOutput(Protocol):
    def key(self, kd: dict, down: bool, fallback_key=None) -> None: ...
    def move_relative(self, dx: int, dy: int) -> None: ...


@dataclass
class RealignResult:
    status: str            # aligned | gave_up | timeout | error | cancelled
    attempts: int
    message: str
    history: list[dict] = field(default_factory=list)


def key_def(name: str) -> dict:
    """Nombre de tecla de la IA («w», «space») → descripción de tecla de Rutinas."""
    return {"char": name} if len(name) == 1 else {"name": name}


class Realigner:
    def __init__(self, provider: VisionAgentProvider, output: ActionOutput, capture: Callable[[], bytes],
                 anchor: bytes, allowed_keys: list[str], *, max_attempts: int = 8, timeout: float = 120.0,
                 cancel: threading.Event, on_progress: Callable[[dict], None] = lambda d: None,
                 look_hint: str = "", sleep: Callable[[float], None] | None = None):
        self.provider = provider
        self.out = output
        self.capture = capture
        self.anchor = anchor
        self.allowed_keys = allowed_keys
        self.max_attempts = max(1, min(int(max_attempts), 30))
        self.timeout = max(10.0, min(float(timeout), 900.0))
        self.cancel = cancel
        self.on_progress = on_progress
        self.look_hint = look_hint
        self._sleep = sleep or self._cancellable_sleep

    def _cancellable_sleep(self, seconds: float) -> None:
        if self.cancel.wait(seconds):
            raise Cancelled()

    def _report(self, attempt: int, message: str, state: str) -> None:
        self.on_progress({"phase": "realign", "realign": {
            "attempt": attempt, "max": self.max_attempts, "provider": self.provider.label,
            "state": state, "message": message[:200]}})

    def run(self) -> RealignResult:
        deadline = time.monotonic() + self.timeout
        history: list[dict] = []
        attempt = 0
        try:
            while attempt < self.max_attempts:
                attempt += 1
                remaining = deadline - time.monotonic()
                if remaining <= 5:
                    return RealignResult("timeout", attempt - 1, "Se acabó el tiempo para volver al inicio.", history)
                self._report(attempt, "Comparando con el punto de inicio…", "thinking")
                current = self.capture()
                ctx = AlignContext(attempt, self.max_attempts, self.allowed_keys, history, self.look_hint)
                corr = self.provider.compare(self.anchor, current, ctx, self.cancel, timeout=remaining)
                log.info("Retorno con IA %d/%d: %s", attempt, self.max_attempts, corr.as_dict())
                history.append({"attempt": attempt, "reason": corr.reason, "matched": corr.matched,
                                "confidence": corr.confidence, "actions": corr.actions})
                if corr.matched and corr.confidence >= MATCH_CONFIDENCE:
                    self._report(attempt, corr.reason or "En el punto de inicio.", "aligned")
                    return RealignResult("aligned", attempt, corr.reason or "En el punto de inicio.", history)
                if not corr.actions:
                    return RealignResult("gave_up", attempt, corr.reason or "La IA no supo cómo volver.", history)
                self._report(attempt, corr.reason or "Corrigiendo posición…", "moving")
                self._execute(corr)
                self._sleep(SETTLE)
            return RealignResult("gave_up", attempt, f"No coincidió tras {attempt} intentos.", history)
        except Cancelled:
            return RealignResult("cancelled", attempt, "Detenido.", history)
        except ProviderError as exc:
            return RealignResult("error", attempt, str(exc), history)

    def _execute(self, corr: Correction) -> None:
        for act in corr.actions:
            kind = act["type"]
            if kind == "key":
                kd = key_def(act["key"])
                self.out.key(kd, True)
                try:
                    self._sleep(act["ms"] / 1000)
                finally:
                    self.out.key(kd, False)  # nunca queda una tecla pulsada, ni al cancelar
            elif kind == "look":
                self._look(act["dx"], act["dy"])
            elif kind == "wait":
                self._sleep(act["ms"] / 1000)

    def _look(self, dx: int, dy: int) -> None:
        steps = max(1, max(abs(dx), abs(dy)) // LOOK_CHUNK)
        sent_x = sent_y = 0
        for i in range(1, steps + 1):
            tx, ty = round(dx * i / steps), round(dy * i / steps)
            self.out.move_relative(tx - sent_x, ty - sent_y)
            sent_x, sent_y = tx, ty
            if i < steps:
                self._sleep(LOOK_INTERVAL)


def look_hint_from_steps(steps: list[dict]) -> str:
    """Pista de escala para la IA: cuánto se giraba la cámara en la propia rutina."""
    totals = []
    for s in steps:
        if s.get("type") == "look":
            totals.append(sum(abs(int(p.get("dx", 0))) for p in s.get("path") or []))
    if not totals:
        return ""
    totals.sort()
    mid = totals[len(totals) // 2]
    return (f"In the recorded routine a typical camera turn used about {mid} horizontal counts "
            f"(largest {totals[-1]}).")


def allowed_keys_from_steps(steps: list[dict]) -> list[str]:
    from .base import BASE_KEYS, FORBIDDEN_KEYS

    keys = list(BASE_KEYS)
    for s in steps:
        if s.get("type") in ("key_down", "key_up"):
            kd = s.get("key") or {}
            name = (kd.get("char") or kd.get("name") or "").lower()
            if name and name not in keys and name not in FORBIDDEN_KEYS:
                keys.append(name)
    return keys[:30]
