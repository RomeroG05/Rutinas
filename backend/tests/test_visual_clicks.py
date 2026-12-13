import threading

import pytest
from PIL import Image, ImageDraw

from engine.ai import codex
from engine.ai.base import ProviderError, shrink_jpeg
from engine.ai.clicks import CLICK_SCHEMA, VisualClicks, click_point
from engine.player import Player
from engine.screens import PointMapper


def _screen(x, y):
    image = Image.new("RGB", (300, 200), "#202938")
    draw = ImageDraw.Draw(image)
    draw.rectangle((x - 20, y - 10, x + 20, y + 10), fill="green", outline="white", width=2)
    draw.text((x - 4, y - 5), "GO", fill="white")
    return image


def test_visual_clicks_use_pre_click_image_and_relocate_a_moved_control(monkeypatch):
    reference = shrink_jpeg(_screen(50, 80), 300, 95)
    current = _screen(180, 100)
    monkeypatch.setattr("engine.ai.clicks.grab_image", lambda *args: current)
    requested = []

    class Store:
        def frame(self, index):
            assert index == 0  # contiene el botón antes del clic
            return reference

    class Provider:
        label = "IA de prueba"

        def ask_images(self, prompt, first, second, schema, cancel, timeout):
            assert first != second and schema is CLICK_SCHEMA
            requested.append(True)
            return {"found": True, "confidence": 0.98, "x": 600, "y": 503, "label": "GO"}

    index = {"region": [-300, 0, 300, 200], "frames": [[0.1], [0.3]]}
    clicks = VisualClicks(Provider(), Store(), index, 12)
    step = {"rt": 0.2, "pos": {"x": -250, "y": 80}}
    search = []
    point = clicks.locate(step, (50, 80), (0, 0, 300, 200), threading.Event(), lambda: search.append(True))
    assert point == (179, 100)
    assert search == requested == [True]

    monkeypatch.setattr("engine.ai.clicks.grab_image", lambda *args: _screen(50, 80))
    assert clicks.locate(step, (50, 80), (0, 0, 300, 200), threading.Event(), pytest.fail) == (50, 80)


@pytest.mark.parametrize("result", [
    {"found": "true", "confidence": 1, "x": 500, "y": 500},
    {"found": True, "confidence": 0.6, "x": 500, "y": 500},
    {"found": True, "confidence": 1, "x": 1001, "y": 0},
])
def test_visual_click_rejects_uncertain_or_invalid_coordinates(result):
    with pytest.raises(ProviderError):
        click_point(result, (0, 0, 300, 200))


def test_player_preserves_button_release_at_the_relocated_control():
    mon = {"x": 0, "y": 0, "width": 300, "height": 200, "primary": True}
    events = []

    class Locator:
        def locate(self, step, estimated, region, cancel, on_search):
            on_search()
            return 180, 100

    class Output:
        def move_absolute(self, x, y):
            events.append(("move", (x, y)))

        def button(self, name, down, position=None):
            events.append((name, down, position))

    player = Player([], [mon], {}, None, lambda _: None, visual_clicks=Locator())
    player.mapper = PointMapper([mon], [mon])
    player.out = Output()
    player._game_buttons, player._game_keys = set(), {}
    player._step_start = 0
    player.only = False
    step = {"rt": 0.2, "button": "left", "pos": {"x": 50, "y": 80}}
    player._do_mouse_down(step)
    player._do_mouse_up(step)
    assert events == [("move", (180, 100)), ("left", True, (180, 100)), ("left", False, (180, 100))]


def test_codex_cli_receives_images_and_structured_response(monkeypatch):
    from pathlib import Path

    monkeypatch.setattr(codex, "cli_command", lambda: ["codex"])

    def fake_run(command, prompt, timeout, cancel, cwd):
        assert command.count("--image") == 2
        assert command[command.index("--sandbox") + 1] == "read-only"
        assert command[command.index("--output-schema") + 1] == "esquema.json"
        assert Path(cwd, "referencia.jpg").read_bytes() == b"reference"
        Path(cwd, "respuesta.json").write_text('{"found": false}', encoding="utf-8")
        return 0, "", ""

    monkeypatch.setattr(codex, "run_cancellable", fake_run)
    result = codex.CodexProvider().ask_images("Locate the target", b"reference", b"current", CLICK_SCHEMA, None, 10)
    assert result == {"found": False}
