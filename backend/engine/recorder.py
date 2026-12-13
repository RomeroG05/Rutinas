"""Grabación global de ratón y teclado con pynput."""
from __future__ import annotations

import logging
import math
import threading
import time
from typing import Callable

from .keys import key_to_dict, same_key

log = logging.getLogger("engine")

MOVE_MIN_INTERVAL = 0.016  # s (~60 muestras por segundo como máximo)
MOVE_MIN_DISTANCE = 2      # px


def _injected(args) -> bool:
    # pynput >= 1.8 añade un argumento "injected" a los callbacks.
    return bool(args and args[-1] is True)


class Recorder:
    def __init__(self, stop_key: dict, on_stop_hotkey: Callable[[], None]):
        self.stop_key = stop_key
        self.on_stop_hotkey = on_stop_hotkey
        self.events: list[dict] = []
        self._lock = threading.Lock()
        self._t0 = 0.0
        self._mouse = None
        self._keyboard = None
        self._stopping = False
        self._last_move = (0.0, -9999, -9999)
        self._stop_key_down = False

    @property
    def count(self) -> int:
        return len(self.events)

    def elapsed(self) -> float:
        return time.perf_counter() - self._t0 if self._t0 else 0.0

    def _add(self, ev: dict):
        if self._stopping:
            return
        ev["t"] = round(time.perf_counter() - self._t0, 4)
        with self._lock:
            self.events.append(ev)

    # -- callbacks --------------------------------------------------------
    def _on_move(self, x, y, *args):
        if _injected(args):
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
        name = getattr(button, "name", "left")
        if name not in ("left", "right", "middle"):
            return
        self._add({"k": "down" if pressed else "up", "x": int(x), "y": int(y), "b": name})

    def _on_scroll(self, x, y, dx, dy, *args):
        if _injected(args):
            return
        self._add({"k": "scroll", "x": int(x), "y": int(y), "dx": int(dx), "dy": int(dy)})

    def _on_press(self, key, *args):
        if _injected(args):
            return
        kd = key_to_dict(key)
        if kd is None:
            return
        if same_key(kd, self.stop_key):
            self._stop_key_down = True
            if not self._stopping:
                self._stopping = True
                threading.Thread(target=self.on_stop_hotkey, daemon=True).start()
            return
        self._add({"k": "kdown", "key": kd})

    def _on_release(self, key, *args):
        if _injected(args):
            return
        kd = key_to_dict(key)
        if kd is None or same_key(kd, self.stop_key):
            return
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
        log.info("Grabación iniciada")

    def stop(self, trim_ui_click: bool = False) -> list[dict]:
        self._stopping = True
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
            while j > 0 and events[j - 1]["k"] == "move":
                j -= 1
            return events[:j]
        if events[i]["k"] not in ("up", "move"):
            break
    return events
