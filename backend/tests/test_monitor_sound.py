"""Grabación y reproducción limitadas a un monitor, y generación de sonidos."""
import wave

from engine.player import Player, normalize_options
from engine.hotkeys import parse_hotkey
from engine.recorder import Recorder
from engine.screens import PointMapper
from engine import sounds

LEFT = {"x": 0, "y": 0, "width": 1920, "height": 1080, "primary": True, "scale": 1.0, "index": 0}
RIGHT = {"x": 1920, "y": 0, "width": 1280, "height": 1024, "primary": False, "scale": 1.0, "index": 1}
SCREENS = [LEFT, RIGHT]


class Key:
    def __init__(self, char):
        self.char = char


def _recorder(area):
    rec = Recorder(parse_hotkey("f9"), on_stop_hotkey=lambda: None, area=area)
    rec._t0 = 1.0
    return rec


def test_recorder_ignores_other_monitor():
    rec = _recorder((1920, 0, 1280, 1024))  # solo el monitor derecho
    rec._on_move(100, 100)                    # fuera
    rec._on_click(100, 100, type("B", (), {"name": "left"}), True)   # clic fuera
    rec._on_press(Key("a"))                   # va a una ventana del otro monitor
    rec._on_release(Key("a"))
    rec._on_click(100, 100, type("B", (), {"name": "left"}), False)
    rec._on_scroll(50, 50, 0, -1)             # fuera
    rec._on_click(2000, 500, type("B", (), {"name": "left"}), True)  # dentro
    rec._on_click(2000, 500, type("B", (), {"name": "left"}), False)
    rec._on_press(Key("b"))
    rec._on_release(Key("b"))
    kinds = [e["k"] for e in rec.events]
    assert kinds == ["down", "up", "kdown", "kup"]
    assert rec.events[2]["key"]["char"] == "b"


def test_recorder_all_monitors():
    rec = _recorder(None)
    rec._on_click(100, 100, type("B", (), {"name": "left"}), True)
    rec._on_click(2000, 100, type("B", (), {"name": "left"}), True)
    assert len(rec.events) == 2


def _player(monitor, only):
    p = Player([], SCREENS, {"monitor": monitor, "only": only}, {"name": "f10"}, lambda e: None)
    p.only = p.opt["only"]
    p.mapper = PointMapper(SCREENS, SCREENS, "auto", "auto" if p.only else monitor)
    p._focus_outside = False
    return p


def _click(m, x):
    return {"type": "click", "pos": {"x": x, "y": 10, "m": m, "rx": 0.1, "ry": 0.1}}


def test_player_only_monitor_skips_other_steps():
    p = _player(1, True)
    steps = [_click(0, 50), {"type": "text", "text": "hola"}, {"type": "wait", "seconds": 1},
             _click(1, 2000), {"type": "text", "text": "adios"}]
    assert [p._keep(s) for s in steps] == [False, False, True, True, True]


def test_player_force_monitor_keeps_everything():
    p = _player(1, False)
    assert p._keep(_click(0, 50))
    assert p.mapper.map(_click(0, 50)["pos"])[0] >= 1920  # llevado al monitor derecho


def test_only_needs_a_monitor():
    assert normalize_options({"only": True})["only"] is False
    assert normalize_options({"monitor": 1, "only": True})["only"] is True


def test_sounds_are_valid_wav(tmp_path, monkeypatch):
    monkeypatch.setattr(sounds, "_DIR", tmp_path)
    for name in ("start", "stop"):
        with wave.open(str(sounds.sound_path(name))) as w:
            assert w.getframerate() == sounds.RATE and w.getnframes() > 5000
