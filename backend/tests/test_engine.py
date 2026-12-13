"""Pruebas del motor que no necesitan pantalla (compilador, teclas y monitores)."""
from engine.compiler import compile_events, routine_duration
from engine.keys import compose
from engine.screens import PointMapper, encode_point, locate

ONE = [{"x": 0, "y": 0, "width": 1920, "height": 1080, "primary": True, "scale": 1.0}]
TWO = [
    {"x": 0, "y": 0, "width": 1920, "height": 1080, "primary": True, "scale": 1.0},
    {"x": 1920, "y": 0, "width": 1280, "height": 1024, "primary": False, "scale": 1.0},
]


def ev(t, k, **kw):
    return {"t": t, "k": k, **kw}


def ch(c, vk=None):
    return {"char": c, "vk": vk}


def test_click_and_double_click():
    events = [
        ev(0.1, "move", x=10, y=10), ev(0.2, "move", x=300, y=200),
        ev(0.3, "down", x=300, y=200, b="left"), ev(0.35, "up", x=300, y=200, b="left"),
        ev(0.5, "down", x=301, y=200, b="left"), ev(0.55, "up", x=301, y=200, b="left"),
    ]
    steps = compile_events(events, ONE)
    assert [s["type"] for s in steps] == ["move", "click"]
    assert steps[1]["count"] == 2


def test_drag():
    events = [ev(0.1, "down", x=10, y=10, b="left"), ev(0.2, "move", x=100, y=100),
              ev(0.3, "up", x=200, y=200, b="left")]
    steps = compile_events(events, ONE)
    assert steps[0]["type"] == "drag" and len(steps[0]["path"]) == 3


def test_text_with_shift_accent_and_backspace():
    events = [
        ev(1.0, "kdown", key={"name": "shift"}), ev(1.05, "kdown", key=ch("H", 72)),
        ev(1.1, "kup", key=ch("H", 72)), ev(1.12, "kup", key={"name": "shift"}),
        ev(1.2, "kdown", key=ch("o", 79)), ev(1.3, "kdown", key=ch("l", 76)),
        ev(1.4, "kdown", key={"char": "´", "dead": True}), ev(1.5, "kdown", key=ch("a", 65)),
        ev(1.6, "kdown", key=ch("x", 88)), ev(1.7, "kdown", key={"name": "backspace"}),
        ev(1.8, "kdown", key={"name": "enter"}),
    ]
    steps = compile_events(events, ONE)
    assert [s["type"] for s in steps] == ["text", "key"]
    assert steps[0]["text"] == "Holá"
    assert steps[0]["chars"][0]["mods"] == ["shift"]
    assert steps[1]["key"] == {"name": "enter"}


def test_hotkey_and_repeat():
    events = [
        ev(0.1, "kdown", key={"name": "ctrl_l"}), ev(0.2, "kdown", key=ch("c", 67)),
        ev(0.3, "kup", key=ch("c", 67)), ev(0.4, "kup", key={"name": "ctrl_l"}),
        ev(1.0, "kdown", key={"name": "down"}), ev(1.1, "kdown", key={"name": "down"}),
        ev(1.2, "kdown", key={"name": "down"}),
    ]
    steps = compile_events(events, ONE)
    assert steps[0]["type"] == "hotkey"
    assert steps[0]["keys"] == [{"name": "ctrl"}, {"char": "c", "vk": 67}]
    assert steps[1]["type"] == "key" and steps[1]["times"] == 3


def test_windows_key_tap_and_altgr_char():
    events = [
        ev(0.1, "kdown", key={"name": "cmd"}), ev(0.2, "kup", key={"name": "cmd"}),
        ev(0.5, "kdown", key={"name": "alt_gr"}), ev(0.6, "kdown", key=ch("@", 50)),
        ev(0.7, "kup", key={"name": "alt_gr"}),
    ]
    steps = compile_events(events, ONE)
    assert steps[0] == {**steps[0], "type": "key", "key": {"name": "cmd"}}
    assert steps[1]["type"] == "text" and steps[1]["text"] == "@"
    assert steps[1]["chars"][0]["mods"] == ["altgr"]


def test_scroll_merges():
    events = [ev(0.1, "scroll", x=500, y=500, dx=0, dy=-1), ev(0.2, "scroll", x=502, y=500, dx=0, dy=-1)]
    steps = compile_events(events, ONE)
    assert len(steps) == 1 and steps[0]["dy"] == -2
    assert routine_duration(steps) > 0


def test_compose():
    assert compose([("´", True), ("e", False), ("¨", True), ("u", False)]) == "éü"
    assert compose([("a", False), ("\b", False), ("b", False)]) == "b"


def test_locate_and_encode():
    assert locate(2000, 10, TWO) == 1
    p = encode_point(1920 + 640, 512, TWO)
    assert p["m"] == 1 and abs(p["rx"] - 0.5) < 1e-3 and abs(p["ry"] - 0.5) < 1e-3


def test_mapper_identical_layout_is_exact():
    m = PointMapper(TWO, TWO)
    assert m.map(encode_point(2500, 300, TWO)) == (2500, 300)


def test_mapper_second_monitor_missing_falls_back_to_primary():
    m = PointMapper(TWO, ONE)
    x, y = m.map(encode_point(1920 + 640, 512, TWO))
    assert 0 <= x < 1920 and 0 <= y < 1080
    assert abs(x - 960) <= 2 and abs(y - 540) <= 2


def test_mapper_smart_keeps_edges():
    big = [{"x": 0, "y": 0, "width": 2560, "height": 1440, "primary": True, "scale": 1.0}]
    m = PointMapper(ONE, big)
    # botón cerrar (esquina superior derecha) sigue pegado a la esquina
    assert m.map(encode_point(1900, 10, ONE)) == (2540, 10)
    # barra de tareas (abajo) sigue a la misma distancia del borde inferior
    assert m.map(encode_point(30, 1070, ONE))[1] == 1430
    # el centro se escala proporcionalmente
    assert m.map(encode_point(960, 540, ONE)) == (1280, 720)


def test_mapper_forced_monitor():
    m = PointMapper(ONE, TWO, monitor=1)
    x, y = m.map(encode_point(960, 540, ONE))
    assert 1920 <= x < 3200
