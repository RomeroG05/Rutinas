"""Retorno automático al punto de origen (visual servoing en bucle cerrado).

Lo más rápido primero:

1. **Giro conocido** (desde la 2.ª vuelta): se deshace el giro neto de la rutina.
2. **Cámara en local** (`vision.CameraServo`): correlación de fase y giro exacto, en
   décimas de segundo. Si después la escena ya se parece a la del inicio, se acabó:
   ni una llamada a la IA.
3. **IA** solo si el personaje está en otro sitio (o el giro era enorme):
   capturar → comparar (IA) → micro-acciones → re-alinear la cámara en local → comprobar
   en local si ya coincide (sin gastar otra llamada en confirmarlo).

Las acciones pasan por un ejecutor (`ActionOutput`), así que el bucle no sabe nada de
Windows, X11 ni uinput.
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
SETTLE = 0.25        # s: tras caminar, dejar que el personaje se pare antes de capturar
SETTLE_LOOK = 0.1    # s: tras girar, basta con que el juego pinte un par de imágenes
LOOK_CHUNK = 120     # cuentas por envío: giros rápidos pero sin saltos enormes
LOOK_INTERVAL = 0.002
AI_IMAGE_WIDTH = 768  # imágenes más pequeñas = menos tokens = respuesta antes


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
                 look_hint: str = "", sleep: Callable[[float], None] | None = None,
                 vision=None, calib=None, pre_look: tuple[int, int] = (0, 0)):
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
        self.vision = vision          # vision.Vision o None (sin numpy o sin captura de inicio)
        self.calib = calib            # vision.Calibration, compartida entre vueltas
        self.pre_look = pre_look
        self.servo = None
        self.ai_calls = 0
        if vision is not None:
            from .vision import Calibration, CameraServo

            self.calib = calib or Calibration()
            self.servo = CameraServo(vision, self.calib, self.capture, self._look,
                                     lambda: self._sleep(SETTLE_LOOK))
        self._anchor_small = None

    def _cancellable_sleep(self, seconds: float) -> None:
        if self.cancel.wait(seconds):
            raise Cancelled()

    def _report(self, attempt: int, message: str, state: str) -> None:
        self.on_progress({"phase": "realign", "realign": {
            "attempt": attempt, "max": self.max_attempts,
            "provider": self.provider.label if self.provider is not None else "",
            "state": state, "message": message[:200]}})

    # -- vía rápida, en local ------------------------------------------------
    def _camera(self):
        """Alinea la cámara en local. Devuelve el resultado o None si no hay visión."""
        if self.servo is None:
            return None
        try:
            res = self.servo.align()
        except Cancelled:
            raise
        except Exception:  # la visión local nunca debe impedir el retorno con IA
            log.exception("Alineación local de la cámara")
            return None
        log.info("Cámara en local: ok=%s perdido=%s iter=%d parecido=%.2f aquí=%.2f desplazamiento=(%.1f, %.1f) "
                 "confianza=%.0f escala=%.2f", res.ok, res.lost, res.iterations, res.score, res.here,
                 res.shift.dx, res.shift.dy, res.shift.peak, res.shift.scale)
        return res

    def _at_origin(self, cam) -> bool:
        return cam is not None and cam.at_origin(self.vision.threshold)

    def _done(self, t0: float, attempt: int, history: list[dict]) -> RealignResult:
        took = time.monotonic() - t0
        how = "sin usar la IA" if self.ai_calls == 0 else (
            "con 1 consulta a la IA" if self.ai_calls == 1 else f"con {self.ai_calls} consultas a la IA")
        msg = f"En el punto de inicio en {took:.1f} s, {how}."
        self._report(attempt, msg, "aligned")
        return RealignResult("aligned", attempt, msg, history)

    def _ai_images(self, shot) -> tuple[bytes, bytes]:
        from .base import shrink_jpeg

        if self._anchor_small is None:
            self._anchor_small = shrink_jpeg(self.anchor, AI_IMAGE_WIDTH)
        return self._anchor_small, shrink_jpeg(shot, AI_IMAGE_WIDTH)

    def run(self) -> RealignResult:
        t0 = time.monotonic()
        deadline = t0 + self.timeout
        history: list[dict] = []
        attempt = 0
        cam = None
        try:
            if any(self.pre_look):
                self._report(0, "Deshaciendo el giro de la vuelta anterior…", "camera")
                self._look(*self.pre_look)
                self._sleep(SETTLE_LOOK)
            if self.servo is not None:
                self._report(0, "Restableciendo la cámara…", "camera")
                cam = self._camera()
                if self._at_origin(cam):
                    return self._done(t0, 0, history)
            if self.provider is None:
                # Solo cámara: basta con que la vista esté girada igual que al empezar.
                if cam is not None and cam.ok:
                    msg = f"Cámara como al empezar en {time.monotonic() - t0:.1f} s."
                    self._report(0, msg, "aligned")
                    return RealignResult("aligned", 0, msg, history)
                why = ("la vista cambió demasiado para reconocerla" if cam is not None and cam.lost
                       else "no se pudo medir el giro")
                return RealignResult("gave_up", 0, f"No se pudo restablecer la cámara: {why}.", history)
            while attempt < self.max_attempts:
                attempt += 1
                remaining = deadline - time.monotonic()
                if remaining <= 5:
                    return RealignResult("timeout", attempt - 1, "Se acabó el tiempo para volver al inicio.", history)
                self._report(attempt, "La IA está comparando con el punto de inicio…", "thinking")
                anchor, current = self._ai_images(self.capture())
                hint = self.look_hint
                if cam is not None and cam.ok:
                    hint = ("The camera orientation has ALREADY been aligned precisely by local image registration. "
                            "The difference is the character's position: use movement keys; only use look if the "
                            "view is obviously rotated. " + hint)
                ctx = AlignContext(attempt, self.max_attempts, self.allowed_keys, history, hint)
                self.ai_calls += 1
                corr = self.provider.compare(anchor, current, ctx, self.cancel, timeout=remaining)
                log.info("Retorno con IA %d/%d: %s", attempt, self.max_attempts, corr.as_dict())
                history.append({"attempt": attempt, "reason": corr.reason, "matched": corr.matched,
                                "confidence": corr.confidence, "actions": corr.actions})
                if corr.matched and corr.confidence >= MATCH_CONFIDENCE:
                    if self.servo is not None:  # remate fino de la cámara, en local
                        self._camera()
                    return self._done(t0, attempt, history)
                if not corr.actions:
                    return RealignResult("gave_up", attempt, corr.reason or "La IA no supo cómo volver.", history)
                self._report(attempt, corr.reason or "Corrigiendo posición…", "moving")
                self._execute(corr)
                self._sleep(SETTLE)
                if self.servo is not None:
                    # Tras moverse: cámara en local y comprobación local; sin gastar otra llamada.
                    cam = self._camera()
                    if self._at_origin(cam):
                        return self._done(t0, attempt, history)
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
