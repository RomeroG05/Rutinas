"""Modo juego: duración de las pulsaciones, cámara relativa y tiempo exacto al reproducir."""
import time
from types import SimpleNamespace

import pytest

from engine.compiler import compile_game_events, routine_duration
from engine.cursor_recovery import recover_game_cursor
from engine import gameinput
from engine.hotkeys import parse_hotkey
from engine.recorder import Recorder
from engine import player as player_mod
from engine.screens import PointMapper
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


@pytest.mark.parametrize(("value", "expected"), [(0.9, 0.9), (-1, 0.0), (99, 30.0), ("nan", 0.0)])
def test_start_delay_accepts_fractional_seconds_within_range(value, expected):
    assert player_mod.normalize_options({"start_delay": value})["start_delay"] == expected


class FakeOut:
    def __init__(self, log):
        self.log = log

    def key(self, kd, down, fallback=None):
        self.log.append(("key", kd["char"], down, time.perf_counter()))

    def move_relative(self, dx, dy):
        self.log.append(("move", dx, dy, time.perf_counter()))

    def button(self, name, down, position=None):
        if position is not None:
            self.move_absolute(*position)
        self.log.append(("button", name, down, time.perf_counter()))

    def move_absolute(self, x, y):
        self.log.append(("goto", x, y))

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


def test_game_cursor_records_absolute_clicks_and_relative_right_drag(monkeypatch):
    from pynput.mouse import Button

    rec = Recorder(parse_hotkey("f9"), lambda: None, game=True, game_cursor=True)
    rec._t0 = 10.0
    rec._raw = object()  # simula los dos callbacks de Windows
    times = iter([10.1, 10.1834, 10.2, 10.25, 10.2512, 10.3, 10.4, 10.5, 10.6])
    monkeypatch.setattr("engine.recorder.time", SimpleNamespace(perf_counter=lambda: next(times)))
    rec._on_move(725, 230)
    rec._on_raw(51, 60)  # cursor libre: el delta en bruto no entra en la rutina
    rec._on_move(740, 244)
    rec._on_click(741, 247, Button.right, True)
    rec._on_move(735, 241)
    rec._on_raw(-5, 4)
    rec._on_raw(3, 7)
    rec._on_click(735, 241, Button.right, False)
    rec._on_click(793, 342, Button.left, True)
    rec._on_click(794, 343, Button.left, False)
    rec._on_scroll(795, 344, 0, -1)

    steps = clean_steps(compile_game_events(rec.events, []))
    assert [s["type"] for s in steps] == ["move", "mouse_down", "look", "mouse_up", "mouse_down", "mouse_up", "wheel"]
    assert steps[0]["timed"] and steps[0]["path"][1]["dt"] == 0.0834
    assert steps[1]["pos"]["x"] == 741
    assert steps[2]["path"] == [{"dx": -5, "dy": 4, "dt": 0.0}, {"dx": 3, "dy": 7, "dt": 0.0012}]
    assert "pos" not in steps[3]

    events = []
    player = player_mod.Player(steps, [], {}, None, lambda _: None)
    player.mapper = PointMapper([], [], "absolute", "auto")
    player.only = False
    player._game_buttons = set()
    player.out = FakeOut(events)
    player._wait_until = lambda _: None
    player._step_start = 0.0
    for step in steps:
        player._exec(step)
    assert [event[:3] for event in events[2:]] == [
        ("goto", 741, 247), ("button", "right", True), ("move", -5, 4), ("move", 3, 7), ("button", "right", False),
        ("goto", 793, 342), ("button", "left", True), ("goto", 794, 343), ("button", "left", False),
        ("goto", 795, 344), ("wheel", 0, -1),
    ]


def test_recovery_uses_video_points_except_during_right_drag():
    steps = [
        {"type": "look", "rt": 0.0, "delay": 0.0, "path": [{"dx": 50, "dy": -70, "dt": 0.0}]},
        {"type": "mouse_down", "button": "right", "rt": 0.1, "delay": 0.1},
        {"type": "look", "rt": 0.15, "delay": 0.05, "path": [{"dx": 30, "dy": 2, "dt": 0.0}]},
        {"type": "mouse_up", "button": "right", "rt": 0.2, "delay": 0.05},
        {"type": "mouse_down", "button": "left", "rt": 0.25, "delay": 0.05},
    ]
    frames = [[0, 0, 0, 100, 200], [0.2, 0, 0, 130, 250], [0.3, 0, 0, 150, 280]]
    recovered = recover_game_cursor(steps, [], frames)
    assert recovered[0]["type"] == "move" and recovered[0]["path"][0]["p"]["x"] == 100
    assert recovered[1]["pos"]["x"] == 115
    assert recovered[2:4] == steps[2:4]
    assert recovered[4]["pos"]["x"] == 140
    assert routine_duration(recovered) == routine_duration(steps)
    assert steps[0]["type"] == "look" and "pos" not in steps[1]


@pytest.mark.parametrize("name", ["x1", "x2", "button8", "button9"])
def test_game_recorder_preserves_side_buttons(name):
    rec = Recorder(parse_hotkey("f9"), lambda: None, game_cursor=True)
    rec._t0 = time.perf_counter()
    rec._on_click(71, 42, SimpleNamespace(name=name), True)
    rec._on_click(71, 42, SimpleNamespace(name=name), False)
    steps = clean_steps(compile_game_events(rec.events, []))
    expected = "x1" if name in ("x1", "button8") else "x2"
    assert [s["type"] for s in steps] == ["mouse_down", "mouse_up"]
    assert [s["button"] for s in steps] == [expected, expected]


@pytest.mark.skipif(not gameinput.IS_WINDOWS, reason="SendInput es específico de Windows")
def test_windows_sends_absolute_position_and_button_in_one_call(monkeypatch):
    calls = []
    geometry = {76: -1024, 77: -40, 78: 2944, 79: 1240}
    monkeypatch.setattr(gameinput.user32, "GetSystemMetrics", geometry.__getitem__)

    def send(count, inputs, size):
        calls.append([(i.u.mi.dx, i.u.mi.dy, i.u.mi.dwFlags, i.u.mi.mouseData) for i in inputs])
        return count

    monkeypatch.setattr(gameinput.user32, "SendInput", send)
    gameinput.GameOutput().button("left", True, (-200, 350))
    assert calls == [[(18354, 20638, 0xE001, 0), (0, 0, 0x0002, 0)]]
    monkeypatch.setattr(gameinput.user32, "SendInput", lambda count, inputs, size: 1)
    with pytest.raises(OSError, match="1 de 2"):
        gameinput.GameOutput().button("left", False, (-200, 350))
