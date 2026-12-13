"""Grabación global de ratón y teclado con pynput."""
from __future__ import annotations

import json
import logging
import math
import threading
import time
from typing import Callable

from .gameinput import MOUSE_BUTTONS
from .hotkeys import ComboTracker, Hotkey
from .keys import key_id, key_to_dict

log = logging.getLogger("engine")

MOVE_MIN_INTERVAL = 0.016  # s (~60 muestras por segundo como máximo)
MOVE_MIN_DISTANCE = 2      # px


def _injected(args) -> bool:
    # pynput >= 1.8 añade un argumento "injected" a los callbacks.
    return bool(args and args[-1] is True)


def _key_id(kd: dict) -> str:
    return json.dumps(kd, sort_keys=True)


class Recorder:
    """Graba ratón y teclado.

    area: rectángulo (x, y, ancho, alto) de un monitor para grabar solo en él, o None
    para grabar en todos. Con un área, los movimientos, clics y desplazamientos de
    fuera no se graban, y tampoco lo que se teclee después de hacer clic fuera
    (iría a una ventana de otro monitor) hasta volver a hacer clic dentro.
    """

    def __init__(self, stop_key: Hotkey, on_stop_hotkey: Callable[[], None],
                 area: tuple[int, int, int, int] | None = None, ignore: list[Hotkey] | None = None,
                 game: bool = False, game_cursor: bool = False):
        self.stop_key = stop_key
        self.on_stop_hotkey = on_stop_hotkey
        self.area = area
        self._focus_outside = False
        self._skipped_buttons: set[str] = set()
        self._recorded_keys: set[str] = set()
        self.events: list[dict] = []
        self._lock = threading.Lock()
        self._t0 = 0.0
        self._mouse = None
        self._keyboard = None
        self._stopping = False
        self._last_move = (0.0, -9999, -9999)
        self._stop_key_down = False
        self._combo = ComboTracker()
        self.ignore = ignore or []  # otros atajos de la app: no se graban
        # Modo juego: movimiento relativo del ratón (cámara) en lugar de posiciones.
        self.game = game or game_cursor
        self.game_cursor = game_cursor
        self._raw = None
        self._last_abs: tuple[int, int] | None = None
        if self.game:
            self.area = None  # la cámara no depende de la pantalla
        # Estado en vivo para el vídeo: cursor y lo que hay pulsado en cada instante.
        self.cursor: tuple[int, int] = (0, 0)
        self._held_keys: dict[str, None] = {}
        self._held_buttons: dict[str, None] = {}

    def probe(self) -> tuple[int, int, str, str]:
        """(x, y, teclas, botones) en este instante; lo consulta la captura de vídeo."""
        return (*self.cursor, " ".join(self._held_keys), " ".join(self._held_buttons))

    @property
    def count(self) -> int:
        return len(self.events)

    def elapsed(self) -> float:
        return time.perf_counter() - self._t0 if self._t0 else 0.0

    def _add(self, ev: dict):
        with self._lock:
            if not self._stopping:
                ev["t"] = round(time.perf_counter() - self._t0, 4)
                self.events.append(ev)

    def _inside(self, x, y) -> bool:
        if self.area is None:
            return True
        ax, ay, aw, ah = self.area
        return ax <= x < ax + aw and ay <= y < ay + ah

    # -- callbacks --------------------------------------------------------
    @property
    def _looking(self) -> bool:
        return self.game and (not self.game_cursor or "right" in self._held_buttons)

    def _on_raw(self, dx: int, dy: int):
        if self._looking:
            self._add({"k": "rel", "dx": int(dx), "dy": int(dy)})

    def _on_move(self, x, y, *args):
        if _injected(args):
            return
        self.cursor = (int(x), int(y))
        if self._looking:
            if self._raw is None:  # sin Raw Input: relativo a partir de las posiciones
                if self._last_abs is not None:
                    dx, dy = int(x) - self._last_abs[0], int(y) - self._last_abs[1]
                    if dx or dy:
                        self._on_raw(dx, dy)
                self._last_abs = (int(x), int(y))
            return
        if self.game_cursor:
            self._last_abs = self.cursor
            self._add({"k": "move", "x": int(x), "y": int(y)})
            return
        if not self._inside(x, y):
            return
        now = time.perf_counter()
        lt, lx, ly = self._last_move
        if now - lt < MOVE_MIN_INTERVAL or math.hypot(x - lx, y - ly) < MOVE_MIN_DISTANCE:
            return
        self._last_move = (now, x, y)
        self._add({"k": "move", "x": int(x), "y": int(y)})

    def _on_click(self, x, y, button, pressed, *args):
        if _injected(args):
            return
        name = getattr(button, "name", None)
        name = {"button8": "x1", "button9": "x2"}.get(name, name)
        if name not in MOUSE_BUTTONS:
            return
        self.cursor = (int(x), int(y))
        if self.game_cursor:
            self._last_abs = self.cursor
        position = self.game_cursor and not self._looking
        if pressed:
            self._held_buttons[name] = None
        else:
            self._held_buttons.pop(name, None)
        if pressed:
            if not self._inside(x, y):
                self._focus_outside = True
                self._skipped_buttons.add(name)
                return
            self._focus_outside = False
        elif name in self._skipped_buttons:
            self._skipped_buttons.discard(name)
            return
        event = {"k": "down" if pressed else "up", "x": int(x), "y": int(y), "b": name}
        if position:
            event["cursor"] = True
        self._add(event)

    def _on_scroll(self, x, y, dx, dy, *args):
        if _injected(args) or not self._inside(x, y):
            return
        event = {"k": "scroll", "x": int(x), "y": int(y), "dx": int(dx), "dy": int(dy)}
        if self.game_cursor and not self._looking:
            event["cursor"] = True
        self._add(event)

    def _on_press(self, key, *args):
        if _injected(args):
            return
        kd = key_to_dict(key)
        if kd is None:
            return
        self._held_keys[key_id(kd)] = None
        self._combo.press(kd)
        if self._combo.matches(kd, self.stop_key):
            self._stop_key_down = True
            if not self._stopping:
                self._stopping = True
                threading.Thread(target=self.on_stop_hotkey, daemon=True).start()
            return
        if self._focus_outside or any(self._combo.matches(kd, h) for h in self.ignore):
            return
        self._recorded_keys.add(_key_id(kd))
        self._add({"k": "kdown", "key": kd})

    def _on_release(self, key, *args):
        if _injected(args):
            return
        kd = key_to_dict(key)
        self._combo.release(kd)
        if kd is not None:
            self._held_keys.pop(key_id(kd), None)
        if kd is None or self.stop_key.main_matches(kd):
            return
        if self.area is not None:
            kid = _key_id(kd)
            if kid not in self._recorded_keys:
                return  # su pulsación no se grabó
            self._recorded_keys.discard(kid)
        self._add({"k": "kup", "key": kd})

    # -- control ----------------------------------------------------------
    def start(self):
        from pynput import keyboard, mouse

        self._t0 = time.perf_counter()
        self._mouse = mouse.Listener(on_move=self._on_move, on_click=self._on_click,
                                     on_scroll=self._on_scroll)
        self._keyboard = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self._mouse.start()
        self._keyboard.start()
        if self.game:
            from .gameinput import raw_mouse_capture

            raw = raw_mouse_capture(self._on_raw)
            if raw is not None and raw.start():
                self._raw = raw
        log.info("Grabación iniciada%s", " (modo juego, ratón en bruto)" if self._raw else " (modo juego)" if self.game else "")

    def stop(self, trim_ui_click: bool = False) -> list[dict]:
        self._stopping = True
        if self._raw is not None:
            self._raw.stop()
        for listener in (self._mouse, self._keyboard):
            try:
                if listener is not None:
                    listener.stop()
            except Exception:  # pragma: no cover
                pass
        with self._lock:
            events = list(self.events)
        if trim_ui_click:
            events = trim_trailing_click(events)
        log.info("Grabación detenida: %d eventos", len(events))
        return events


def trim_trailing_click(events: list[dict]) -> list[dict]:
    """Quita el último clic (el del botón «Terminar» de la propia interfaz)."""
    for i in range(len(events) - 1, -1, -1):
        if events[i]["k"] == "down":
            j = i
            # También los movimientos que llevaron el ratón hasta ese botón.
            while j > 0 and events[j - 1]["k"] in ("move", "rel"):
                j -= 1
            return events[:j]
        if events[i]["k"] not in ("up", "move", "rel"):
            break
    return events
