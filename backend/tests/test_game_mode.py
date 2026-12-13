"""Modo juego: duración de las pulsaciones, cámara relativa y tiempo exacto al reproducir."""
import time

import pytest

from engine.compiler import compile_game_events, routine_duration
from engine import player as player_mod
from routines.validation import clean_steps


def _events():
    ev = [{"k": "kdown", "key": {"char": "w", "vk": 87}, "t": 0.5}]
    # Repetición automática de Windows al mantener la W
    ev += [{"k": "kdown", "key": {"char": "w", "vk": 87}, "t": 0.53 + i * 0.033} for i in range(20)]
    # Cámara: 500 lecturas de 1 px, una por milisegundo (de 1,0 s a 1,5 s)
    ev += [{"k": "rel", "dx": 1, "dy": 0, "t": round(1.0 + i * 0.001, 4)} for i in range(500)]
    ev += [{"k": "down", "x": 0, "y": 0, "b": "left", "t": 2.0},
           {"k": "up", "x": 0, "y": 0, "b": "left", "t": 2.2},
           {"k": "kup", "key": {"char": "w", "vk": 87}, "t": 3.0},
           {"k": "kup", "key": {"char": "a", "vk": 65}, "t": 3.1}]  # pulsada antes de grabar
    return sorted(ev, key=lambda e: e["t"])


def test_compiles_holds_and_camera():
    steps = compile_game_events(_events())
    assert [s["type"] for s in steps] == ["key_down", "look", "mouse_down", "mouse_up", "key_up"]
    look = steps[1]
    assert sum(p["dx"] for p in look["path"]) == 500          # no se pierde movimiento
    assert 55 <= len(look["path"]) <= 70                      # agrupado en tramos de 8 ms
    # Momentos exactos: la W se mantiene 2,5 s en total
    t, times = 0.0, []
    for s in steps:
        t += s["delay"] + sum(p["dt"] for p in s.get("path", []))
        times.append(t)
    assert times[0] == pytest.approx(0.5, abs=1e-3)
    assert times[-1] - times[0] == pytest.approx(2.5, abs=0.01)
    assert routine_duration(steps) == pytest.approx(3.0, abs=0.01)
    assert clean_steps(steps)  # pasan la validación


class FakeOut:
    def __init__(self, log):
        self.log = log

    def key(self, kd, down, fallback=None):
        self.log.append(("key", kd["char"], down, time.perf_counter()))

    def move_relative(self, dx, dy):
        self.log.append(("move", dx, dy, time.perf_counter()))

    def button(self, name, down):
        self.log.append(("button", name, down, time.perf_counter()))

    def wheel(self, dx, dy):
        self.log.append(("wheel", dx, dy, time.perf_counter()))

    has_keycodes = True

    def close(self):
        pass


class FakeCtl:
    def __init__(self, *a, **k):
        pass

    def press(self, *a):
        pass

    def release(self, *a):
        pass


def test_player_keeps_exact_timing(monkeypatch):
    log = []
    monkeypatch.setattr(player_mod, "GameOutput", lambda *a, **k: FakeOut(log))
    import pynput.keyboard
    import pynput.mouse

    monkeypatch.setattr(pynput.keyboard, "Controller", FakeCtl)
    monkeypatch.setattr(pynput.mouse, "Controller", FakeCtl)
    look = {"type": "look", "delay": 0.1, "path": [{"dx": 5, "dy": 0, "dt": 0.0 if i == 0 else 0.01} for i in range(30)]}
    steps = [{"type": "key_down", "delay": 0, "key": {"char": "w"}}, look,
             {"type": "key_up", "delay": 0.2, "key": {"char": "w"}}]
    p = player_mod.Player(steps, [], {"repeat": 1}, None, lambda e: None)
    p._start_abort_listener = lambda: None
    assert p.run() == ("completed", None)
    keys = [e for e in log if e[0] == "key"]
    moves = [e for e in log if e[0] == "move"]
    assert sum(m[1] for m in moves) == 150
    held = keys[1][3] - keys[0][3]                     # 0,1 + 0,29 + 0,2 = 0,59 s
    assert held == pytest.approx(0.59, abs=0.03)
    assert moves[-1][3] - moves[0][3] == pytest.approx(0.29, abs=0.03)
