"""Atajos configurables: teclas sueltas y combinaciones."""
import pytest

from engine.hotkeys import ComboTracker, HotkeyError, parse_hotkey
from engine.recorder import Recorder


class K:
    """Tecla falsa con carácter (como pynput.KeyCode)."""

    def __init__(self, char=None, vk=None):
        self.char, self.vk = char, vk


def test_parse_and_normalize():
    hk = parse_hotkey(" Shift+CTRL+r ")
    assert hk.spec == "ctrl+shift+r"
    assert hk.label == "Ctrl + Mayús + R"
    assert parse_hotkey("f8").label == "F8"


@pytest.mark.parametrize("bad", ["", "r", "shift+r", "space", "ctrl", "ctrl+a+b", "ctrl+ñ", "ctrl+enter"])
def test_rejects_unsafe_or_invalid(bad):
    with pytest.raises(HotkeyError):
        parse_hotkey(bad)


def test_tracker_requires_exact_modifiers():
    hk = parse_hotkey("ctrl+shift+r")
    t = ComboTracker()
    t.press({"name": "ctrl_l"})
    assert not t.matches({"char": "r"}, hk)          # falta Mayús
    t.press({"name": "shift"})
    assert t.matches({"char": "R"}, hk)
    t.press({"name": "alt_l"})
    assert not t.matches({"char": "r"}, hk)          # sobra Alt
    t.release({"name": "alt_l"})
    assert t.matches({"char": "r"}, hk)


def test_single_f_key():
    t = ComboTracker()
    assert t.matches({"name": "f8"}, parse_hotkey("f8"))
    t.press({"name": "ctrl"})
    assert not t.matches({"name": "f8"}, parse_hotkey("f8"))


def _rec(stop, ignore=()):
    fired = []
    rec = Recorder(parse_hotkey(stop), on_stop_hotkey=lambda: fired.append(1), ignore=list(ignore))
    rec._t0 = 1.0
    return rec, fired


def test_recorder_stops_on_combo_and_does_not_record_it():
    from pynput.keyboard import Key

    rec, fired = _rec("ctrl+shift+s")
    rec._on_press(K("h"))
    rec._on_release(K("h"))
    rec._on_press(Key.ctrl_l)
    rec._on_press(Key.shift)
    rec._on_press(K("S"))
    assert rec._stopping
    assert [e["key"].get("char") for e in rec.events if e["k"] == "kdown"][0] == "h"
    assert not any(e["key"].get("char") in ("s", "S") for e in rec.events)


def test_recorder_ignores_other_app_hotkeys():
    from pynput.keyboard import Key

    rec, _ = _rec("f9", ignore=[parse_hotkey("f8")])
    rec._on_press(Key.f8)
    rec._on_press(K("a"))
    assert [e["key"] for e in rec.events if e["k"] == "kdown"] == [{"char": "a", "vk": None}]
