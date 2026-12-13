"""Vídeo de la grabación, retorno con IA y entrada de bajo nivel de Linux (sin pantalla ni red)."""
import json
import threading
import time

import pytest

from engine import video
from engine.ai import base
from engine.ai.base import AlignContext, Correction, ProviderError, extract_json, parse_correction
from engine.ai.servo import Realigner, allowed_keys_from_steps, look_hint_from_steps
from engine.compiler import compile_events, compile_game_events


# -- vídeo -----------------------------------------------------------------------

def _fake_grabber(region):
    w, h = region[2], region[3]
    return bytes([40, 80, 160, 0]) * (w * h), (w, h)  # BGRX de un color


def test_frame_recorder_writes_aligned_index(tmp_path):
    state = {"x": 10, "y": 20}
    rec = video.FrameRecorder(tmp_path, (0, 0, 320, 200), video.VideoQuality(20, 160, 60), time.perf_counter(),
                              lambda: (state["x"], state["y"], "c:w n:space", "left"), grabber=_fake_grabber)
    rec.start()
    time.sleep(0.4)
    index = rec.stop()
    frames = index["frames"]
    assert 4 <= len(frames) <= 10
    assert index["width"] == 160 and index["height"] == 100  # reducido a la mitad
    # Tiempos crecientes, con el ritmo pedido (20 fps = 50 ms).
    ts = [f[0] for f in frames]
    assert ts == sorted(ts) and ts[1] - ts[0] == pytest.approx(0.05, abs=0.03)
    # Fotogramas contiguos en un único archivo y legibles uno a uno.
    assert all(frames[i][1] + frames[i][2] == frames[i + 1][1] for i in range(len(frames) - 1))
    store = video.FrameStore(tmp_path)
    assert store.frame(2)[:2] == b"\xff\xd8"  # JPEG
    assert store.frame(len(frames)) is None
    assert frames[0][3:] == [10, 20, "c:w n:space", "left"]


def test_frame_recorder_stops_at_size_limit(tmp_path):
    rec = video.FrameRecorder(tmp_path, (0, 0, 64, 64), video.VideoQuality(50, 64, 60), time.perf_counter(),
                              lambda: (0, 0, "", ""), max_bytes=2500, grabber=_fake_grabber)
    rec.start()
    time.sleep(0.4)
    index = rec.stop()
    assert index["truncated"] is True
    assert index["bytes"] <= 2500


def test_frame_recorder_without_frames_leaves_nothing(tmp_path):
    rec = video.FrameRecorder(tmp_path, (0, 0, 64, 64), video.VideoQuality(1, 64, 60), time.perf_counter() + 60,
                              lambda: (0, 0, "", ""), grabber=_fake_grabber)
    rec.start()
    assert rec.stop() is None
    assert not (tmp_path / video.DATA_FILE).exists()


def test_steps_keep_recording_time_for_video():
    mons = [{"x": 0, "y": 0, "width": 1920, "height": 1080, "primary": True, "scale": 1.0}]
    steps = compile_events([
        {"k": "down", "x": 100, "y": 100, "b": "left", "t": 2.5},
        {"k": "up", "x": 100, "y": 100, "b": "left", "t": 2.6},
        {"k": "kdown", "key": {"char": "a"}, "t": 4.0},
    ], mons)
    assert [s["rt"] for s in steps] == [2.5, 4.0]
    game = compile_game_events([{"k": "kdown", "key": {"char": "w"}, "t": 1.25},
                                {"k": "kup", "key": {"char": "w"}, "t": 2.0}])
    assert [s["rt"] for s in game] == [1.25, 2.0]


# -- validación de lo que propone la IA -------------------------------------------

def test_parse_correction_whitelists_and_clamps():
    data = {"matched": False, "confidence": 3, "reason": "x" * 1000, "actions": [
        {"type": "look", "dx": 99999, "dy": -5},
        {"type": "key", "key": "W", "ms": 99999},
        {"type": "key", "key": "alt", "ms": 100},       # prohibida
        {"type": "key", "key": "f4", "ms": 100},        # prohibida
        {"type": "key", "key": "p", "ms": 100},         # no permitida en esta rutina
        {"type": "shell", "cmd": "rm -rf /"},           # desconocida
        {"type": "wait", "ms": -4},                     # vacía
    ]}
    c = parse_correction(data, ["w", "a", "s", "d", "alt", "f4"])
    assert c.confidence == 1.0 and len(c.reason) == 300
    assert c.actions == [{"type": "look", "dx": base.MAX_LOOK, "dy": -5},
                         {"type": "key", "key": "w", "ms": base.MAX_KEY_MS}]


def test_parse_correction_limits_number_of_actions():
    data = {"matched": False, "confidence": 0.1, "reason": "", "actions": [{"type": "wait", "ms": 10}] * 50}
    assert len(parse_correction(data, []).actions) == base.MAX_ACTIONS


def test_extract_json_from_markdown_and_errors():
    assert extract_json('Claro:\n```json\n{"matched": true, "a": "}"}\n```') == {"matched": True, "a": "}"}
    assert extract_json('texto {"x": {"y": 1}} más') == {"x": {"y": 1}}
    with pytest.raises(ProviderError):
        extract_json("sin json")


def test_allowed_keys_and_look_hint_from_routine():
    steps = [{"type": "key_down", "key": {"char": "E"}}, {"type": "key_down", "key": {"name": "alt"}},
             {"type": "look", "path": [{"dx": 30, "dy": 0, "dt": 0}, {"dx": -50, "dy": 0, "dt": 0.01}]}]
    keys = allowed_keys_from_steps(steps)
    assert "w" in keys and "e" in keys and "alt" not in keys
    assert "80" in look_hint_from_steps(steps)


# -- bucle de realineación ----------------------------------------------------------

class ScriptedProvider(base.VisionAgentProvider):
    id, label = "fake", "Falsa"

    def __init__(self, replies):
        self.replies = list(replies)
        self.contexts = []

    def status(self):
        return base.ProviderStatus("fake", "Falsa", True, True, "")

    def test(self):
        return "ok"

    def compare(self, anchor, current, ctx, cancel, timeout):
        self.contexts.append(ctx)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class RecordingOutput:
    def __init__(self):
        self.log = []

    def key(self, kd, down, fallback_key=None):
        self.log.append(("key", kd, down))

    def move_relative(self, dx, dy):
        self.log.append(("move", dx, dy))


def _realigner(provider, out=None, cancel=None, **kw):
    return Realigner(provider, out or RecordingOutput(), lambda: b"current", b"anchor", ["w", "a"],
                     cancel=cancel or threading.Event(), sleep=lambda s: None, **kw)


def test_realigner_corrects_then_confirms():
    provider = ScriptedProvider([
        Correction(False, 0.2, "girar y avanzar", [{"type": "look", "dx": 100, "dy": -20},
                                                  {"type": "key", "key": "w", "ms": 300}]),
        Correction(True, 0.9, "igual", []),
    ])
    out = RecordingOutput()
    progress = []
    res = _realigner(provider, out, on_progress=progress.append).run()
    assert res.status == "aligned" and res.attempts == 2
    moves = [e for e in out.log if e[0] == "move"]
    assert sum(m[1] for m in moves) == 100 and sum(m[2] for m in moves) == -20
    assert len(moves) == 1  # 100 cuentas caben en un solo envío (tramos de 120)
    assert [e for e in out.log if e[0] == "key"] == [("key", {"char": "w"}, True), ("key", {"char": "w"}, False)]
    # La segunda llamada recibe el historial de la primera (bucle cerrado).
    assert provider.contexts[1].history[0]["actions"][0]["dx"] == 100
    assert progress[-1]["realign"]["state"] == "aligned"


def test_realigner_does_not_recheck_camera_after_ai_confirms(monkeypatch):
    provider = ScriptedProvider([Correction(True, 0.95, "misma vista", [])])
    out = RecordingOutput()
    realigner = _realigner(provider, out)
    checks = []
    realigner.servo = object()
    monkeypatch.setattr(realigner, "_camera", lambda: checks.append("camera"))

    assert realigner.run().status == "aligned"
    assert checks == ["camera"]


def test_realigner_low_confidence_is_not_a_match_and_gives_up():
    provider = ScriptedProvider([Correction(True, 0.3, "no estoy seguro", []),])
    res = _realigner(provider).run()
    assert res.status == "gave_up"


def test_realigner_stops_after_max_attempts():
    step = Correction(False, 0.1, "más", [{"type": "wait", "ms": 10}])
    res = _realigner(ScriptedProvider([step] * 5), max_attempts=3).run()
    assert res.status == "gave_up" and res.attempts == 3


def test_realigner_reports_provider_errors_and_cancel():
    assert _realigner(ScriptedProvider([ProviderError("sin sesión")])).run().status == "error"
    cancel = threading.Event()
    cancel.set()
    provider = ScriptedProvider([base.Cancelled()])
    assert _realigner(provider, cancel=cancel).run().status == "cancelled"


def test_realigner_never_leaves_a_key_pressed_when_cancelled():
    cancel = threading.Event()
    out = RecordingOutput()

    def sleep(_):
        cancel.set()
        raise base.Cancelled()

    r = Realigner(ScriptedProvider([Correction(False, 0, "", [{"type": "key", "key": "w", "ms": 500}])]), out,
                  lambda: b"", b"", ["w"], cancel=cancel, sleep=sleep)
    assert r.run().status == "cancelled"
    assert out.log == [("key", {"char": "w"}, True), ("key", {"char": "w"}, False)]


# -- el reproductor con retorno con IA ------------------------------------------------

def _fake_player_env(monkeypatch, log):
    from engine import player as player_mod
    import pynput.keyboard
    import pynput.mouse

    class Out(RecordingOutput):
        has_keycodes = True

        def __init__(self, *a, **k):
            super().__init__()
            self.log = log

        def button(self, name, down):
            pass

        def wheel(self, dx, dy):
            pass

        def close(self):
            pass

    class Ctl:
        def __init__(self, *a, **k):
            pass

        press = release = lambda *a: None

    monkeypatch.setattr(player_mod, "GameOutput", Out)
    monkeypatch.setattr(pynput.keyboard, "Controller", Ctl)
    monkeypatch.setattr(pynput.mouse, "Controller", Ctl)
    monkeypatch.setattr(video, "grab_jpeg", lambda region, w=0, q=0: b"jpeg")
    # Nunca capturar la pantalla real en las pruebas.
    monkeypatch.setattr(video, "grab_image", lambda region, w=0: b"jpeg")
    return player_mod


@pytest.mark.parametrize("each,expected_calls", [(False, 1), (True, 2)])
def test_player_returns_to_origin_before_loop(monkeypatch, each, expected_calls):
    log = []
    player_mod = _fake_player_env(monkeypatch, log)
    provider = ScriptedProvider([Correction(True, 0.95, "ok", [])] * 3)
    plan = player_mod.RealignPlan(provider=provider, anchor=b"a", region=(0, 0, 10, 10), each=each)
    steps = [{"type": "key_down", "delay": 0, "key": {"char": "w"}}, {"type": "key_up", "delay": 0.01, "key": {"char": "w"}}]
    p = player_mod.Player(steps, [], {"repeat": 2, "pause_between": 0}, None, lambda e: None, realign=plan)
    p._start_abort_listener = lambda: None
    assert p.run() == ("completed", None)
    assert len(provider.contexts) == expected_calls
    assert p.notes == []


def test_player_keeps_playing_and_notes_when_ai_fails(monkeypatch):
    player_mod = _fake_player_env(monkeypatch, [])
    plan = player_mod.RealignPlan(provider=ScriptedProvider([ProviderError("Gemini rechazó la clave")]),
                                  anchor=b"a", region=(0, 0, 10, 10))
    p = player_mod.Player([{"type": "wait", "delay": 0, "seconds": 0}], [], {"repeat": 1}, None, lambda e: None,
                          realign=plan)
    p._start_abort_listener = lambda: None
    assert p.run() == ("completed", None)
    assert p.notes and "Gemini rechazó la clave" in p.notes[0]


# -- proveedores (sin red ni CLI) ----------------------------------------------------

def test_claude_provider_uses_structured_output(monkeypatch):
    from engine.ai import claude_code

    seen = {}

    def fake_run(cmd, stdin_text, timeout, cancel, cwd=None, env=None):
        import os

        seen["cmd"], seen["files"] = cmd, sorted(os.listdir(cwd))
        return 0, json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "",
                              "structured_output": {"matched": False, "confidence": 0.4, "reason": "a la izquierda",
                                                    "actions": [{"type": "look", "dx": -200, "dy": 0}]}}), ""

    monkeypatch.setattr(claude_code, "find_cli", lambda: "/usr/bin/claude")
    monkeypatch.setattr(claude_code, "run_cancellable", fake_run)
    p = claude_code.ClaudeCodeProvider(model="sonnet")
    # /usr/bin/claude no existe: la sesión rápida falla y pasa sola al modo de una llamada por intento.
    c = p.compare(b"A", b"B", AlignContext(1, 8, ["w"]), threading.Event(), 30)
    assert p._stream_ok is False
    assert c.actions == [{"type": "look", "dx": -200, "dy": 0}]
    assert seen["files"] == ["current.jpg", "reference.jpg"]
    cmd = seen["cmd"]
    assert "-p" in cmd and "--json-schema" in cmd and cmd[cmd.index("--tools") + 1] == "Read"
    assert "--bare" not in cmd and cmd[cmd.index("--model") + 1] == "sonnet"


def test_claude_provider_with_api_key_uses_bare(monkeypatch):
    from engine.ai import claude_code

    cmd, env = claude_code.ClaudeCodeProvider(api_key="sk-test")._command("claude", None)
    assert "--bare" in cmd and env["ANTHROPIC_API_KEY"] == "sk-test"


def test_gemini_provider_builds_multimodal_request(monkeypatch):
    from engine.ai import gemini

    seen = {}

    def fake_call(self, body, cancel, timeout):
        seen["body"] = body
        return {"candidates": [{"content": {"parts": [{"text": '{"matched": true, "confidence": 0.8, '
                                                                 '"reason": "igual", "actions": []}'}]}}]}

    monkeypatch.setattr(gemini.GeminiProvider, "_call", fake_call)
    c = gemini.GeminiProvider("k" * 30).compare(b"A", b"B", AlignContext(1, 8, ["w"]), threading.Event(), 30)
    assert c.matched and c.confidence == 0.8
    parts = seen["body"]["contents"][0]["parts"]
    assert [p["inline_data"]["mime_type"] for p in parts if "inline_data" in p] == ["image/jpeg", "image/jpeg"]
    schema = seen["body"]["generationConfig"]["responseSchema"]
    assert schema["type"] == "OBJECT" and schema["properties"]["actions"]["items"]["type"] == "OBJECT"


def test_gemini_without_key_is_not_configured():
    from engine.ai import gemini

    st = gemini.GeminiProvider(None).status()
    assert not st.configured and "aistudio" in st.detail


# -- claves ----------------------------------------------------------------------------

def test_secret_store_roundtrip_never_exposes_value(tmp_path, monkeypatch):
    from engine.secret_store import SecretStore

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    store = SecretStore(tmp_path)
    assert store.describe("gemini_api_key")["configured"] is False
    store.set("gemini_api_key", "  AIzaSyEXAMPLE-key-1234  ")
    assert store.get("gemini_api_key") == "AIzaSyEXAMPLE-key-1234"
    desc = store.describe("gemini_api_key")
    assert desc == {"configured": True, "source": desc["source"], "hint": "1234"}
    assert "AIzaSyEXAMPLE" not in (tmp_path / "secrets.json").read_text()  # nunca en claro en Windows
    store.delete("gemini_api_key")
    assert store.get("gemini_api_key") is None
    monkeypatch.setenv("GEMINI_API_KEY", "from-env-abcd")
    assert store.describe("gemini_api_key")["source"] == "env:GEMINI_API_KEY"


# -- Linux: uinput y XInput2 (lógica pura) ------------------------------------------------

def test_uinput_structures_and_key_codes():
    from engine import linux_input as li

    assert li._USER_DEV.size == 1116  # struct uinput_user_dev
    assert li._EVENT.size in (16, 24)  # struct input_event (32 / 64 bits)
    assert li.UI_SET_EVBIT == 0x40045564 and li.UI_DEV_CREATE == 0x5501
    inp = li.LinuxInput.__new__(li.LinuxInput)
    inp._keymap = li._XKeymap.__new__(li._XKeymap)
    inp._keymap.display = None  # sin servidor X: distribución de EE. UU.
    assert inp.evdev_code({"char": "w"}) == 17
    assert inp.evdev_code({"char": "W"}) == 17
    assert inp.evdev_code({"char": "!"}) == 2
    assert inp.evdev_code({"name": "space"}) == 57
    assert inp.evdev_code({"name": "f24"}) == 194
    assert inp.evdev_code({"char": "ñ"}) is None  # sin X: se usa el respaldo


def test_xi_raw_valuator_parsing():
    from engine.linux_rawmouse import parse_raw

    assert parse_raw(bytes([0b11]), [3.5, -2.0]) == (3.5, -2.0)
    assert parse_raw(bytes([0b10]), [7.0]) == (0.0, 7.0)          # solo eje Y
    assert parse_raw(bytes([0b101]), [1.0, 9.0]) == (1.0, 0.0)     # X y un eje que no es Y


# -- Gemini con la aplicación Antigravity (sin clave) y «Conectar» ---------------------

def test_antigravity_models_and_command(monkeypatch):
    from engine.ai import antigravity as ag

    assert ag.parse_models("Fetching available models...\ngemini-x-low\tX (Low)\ngemini-x-high\tX (High)\n") == [
        {"id": "gemini-x-low", "name": "X (Low)"}, {"id": "gemini-x-high", "name": "X (High)"}]
    p = ag.AntigravityProvider()
    monkeypatch.setattr(p, "models", lambda: [{"id": "gemini-x-high", "name": ""}, {"id": "gemini-x-low", "name": ""}])
    cmd = p._command("agy", "hola mundo", {"type": "object"}, 60)
    assert cmd[-1] == "-p=hola mundo"  # el texto va pegado a -p
    assert "--sandbox" in cmd and cmd[cmd.index("--model") + 1] == "gemini-x-low"
    assert cmd[cmd.index("--print-timeout") + 1] == "60s"
    assert "--json-schema" in cmd


def test_antigravity_compare_parses_structured_output(monkeypatch):
    from engine.ai import antigravity as ag
    from engine.ai.base import AlignContext

    p = ag.AntigravityProvider("m")
    seen = {}

    def fake_run(prompt, files, schema, cancel, timeout):
        seen.update(files=sorted(files), schema=schema is not None)
        return {"status": "SUCCESS", "structured_output": {"matched": False, "confidence": 0.9, "reason": "r",
                                                           "actions": [{"type": "look", "dx": -80, "dy": 0}]}}

    monkeypatch.setattr(p, "_run", fake_run)
    corr = p.compare(b"a", b"b", AlignContext(1, 8, {"w"}, [], None), None, 30)
    assert seen == {"files": ["current.jpg", "reference.jpg"], "schema": True}
    assert corr.actions == [{"type": "look", "dx": -80, "dy": 0}]


def test_gemini_prefers_app_then_key():
    from engine.ai.antigravity import GeminiAuto
    from engine.ai.base import ProviderStatus

    class Fake:
        def __init__(self, ok, name):
            self.ok, self.name = ok, name

        def status(self):
            return ProviderStatus("gemini", "Gemini", True, self.ok, self.name, extra={})

        def test(self):
            return self.name

    assert GeminiAuto(Fake(True, "app"), Fake(True, "api")).test() == "app"
    assert GeminiAuto(Fake(False, "app"), Fake(True, "api")).test() == "api"
    st = GeminiAuto(Fake(False, "app"), Fake(False, "api")).status()
    assert not st.configured and st.detail == "app"  # sin nada: se ofrece «Conectar» con la aplicación


def test_connect_opens_login_of_each_app(monkeypatch):
    from engine.ai import antigravity, claude_code, connect

    monkeypatch.setattr(claude_code, "find_cli", lambda: "/x/claude")
    monkeypatch.setattr(antigravity, "find_cli", lambda: None)
    opened = []
    monkeypatch.setattr(connect, "open_terminal", lambda cmd, title: opened.append((cmd, title)) or True)
    assert connect.connect("claude")["opened"] is True
    assert opened == [(["/x/claude", "auth", "login"], "Claude Code")]
    res = connect.connect("gemini")
    assert res["opened"] is False and "no está instalado" in res["message"]


# -- Vía rápida: cámara alineada en local, sin IA --------------------------------------

def _panorama():
    import numpy as np
    from PIL import Image, ImageDraw

    rng = np.random.default_rng(7)
    w, h = 640, 360
    pano = Image.new("RGB", (w * 5, h), (110, 160, 220))
    d = ImageDraw.Draw(pano)
    for _ in range(300):
        x = int(rng.integers(0, w * 5))
        top = int(rng.integers(30, 150))
        color = tuple(int(v) for v in rng.integers(40, 200, 3))
        d.rectangle([x, int(h * .62) - top, x + int(rng.integers(6, 40)), int(h * .62)], fill=color)
    d.rectangle([0, int(h * .62), w * 5, h], fill=(80, 130, 60))
    return pano, w, h


class FakeGame:
    """Juego simulado: la cámara gira 0,5 px por cuenta; HUD y personaje fijos en pantalla."""

    def __init__(self, yaw_px: float = 0.0, pos: int = 0, px_per_count: float = 0.5):
        from PIL import ImageDraw

        self.pano, self.w, self.h = _panorama()
        self.yaw = yaw_px
        self.pos = pos            # «posición» del personaje: también desplaza la vista
        self.k = px_per_count
        self.log = []
        self._draw = ImageDraw

    def view(self, yaw=None):
        x = int(round(self.w * 2 + (self.yaw if yaw is None else yaw)))
        # Caminar acerca o aleja la escena (no es un simple desplazamiento como girar).
        zoom = 1 + 0.25 * self.pos
        cw, ch = self.w / zoom, self.h / zoom
        cx, cy = x + self.w / 2, self.h / 2
        im = self.pano.crop((round(cx - cw / 2), round(cy - ch / 2), round(cx + cw / 2), round(cy + ch / 2)))
        im = im.resize((self.w, self.h))
        d = self._draw.Draw(im)
        d.rectangle([280, 190, 360, 350], fill=(200, 60, 160))  # personaje en tercera persona
        d.rectangle([10, 320, 210, 345], fill=(20, 20, 20))      # HUD
        return im

    # ActionOutput
    def move_relative(self, dx, dy):
        self.yaw += dx * self.k
        self.log.append(("move", dx, dy))

    def key(self, kd, down, fallback_key=None):
        self.log.append(("key", kd, down))
        if down and kd.get("char") == "w":
            self.pos -= 1


def _fast_realigner(game, provider, anchor, **kw):
    import threading

    from engine.ai.servo import Realigner
    from engine.ai.vision import Vision

    return Realigner(provider, game, game.view, anchor, ["w", "a", "s", "d"], cancel=threading.Event(),
                     sleep=lambda s: None, vision=Vision(anchor), **kw)


def test_fast_path_aligns_camera_without_ai():
    import io

    game = FakeGame(yaw_px=0)
    buf = io.BytesIO()
    game.view().save(buf, "JPEG", quality=90)
    anchor = buf.getvalue()
    game.yaw = 173.0  # la cámara quedó girada
    provider = ScriptedProvider([])  # si se llamara a la IA, fallaría
    r = _fast_realigner(game, provider, anchor)
    res = r.run()
    assert res.status == "aligned", res.message
    assert r.ai_calls == 0 and "sin usar la IA" in res.message
    assert abs(game.yaw) < 3  # alineada a menos de 3 px
    assert r.calib.kx is not None and abs(abs(r.calib.kx) - 0.5 * 320 / 640) < 0.05


def test_fast_path_reuses_calibration_and_dead_reckoning():
    import io

    from engine.ai.vision import Calibration

    game = FakeGame()
    buf = io.BytesIO()
    game.view().save(buf, "JPEG", quality=90)
    anchor = buf.getvalue()
    game.yaw = 900.0  # giro grande: la vuelta giró 1800 cuentas
    calib = Calibration(kx=-0.25)
    r = _fast_realigner(game, ScriptedProvider([]), anchor, calib=calib, pre_look=(-1800, 0))
    res = r.run()
    assert res.status == "aligned" and r.ai_calls == 0
    assert abs(game.yaw) < 3


def test_fast_path_uses_ai_only_for_position():
    import io

    game = FakeGame()
    buf = io.BytesIO()
    game.view().save(buf, "JPEG", quality=90)
    anchor = buf.getvalue()
    game.pos = 1        # el personaje se movió
    game.yaw = 60.0
    provider = ScriptedProvider([Correction(False, 0.8, "avanzar", [{"type": "key", "key": "w", "ms": 200}])])
    r = _fast_realigner(game, provider, anchor)
    res = r.run()
    assert res.status == "aligned", res.message
    assert r.ai_calls == 1  # una sola consulta: la confirmación es local
    assert "ALREADY been aligned" in provider.contexts[0].look_hint
    assert game.pos == 0 and abs(game.yaw) < 3


FAKE_CLAUDE = r"""
import json, sys
n = 0
for line in sys.stdin:
    msg = json.loads(line)
    content = msg["message"]["content"]
    kinds = [c["type"] for c in content]
    n += 1
    print(json.dumps({"type": "system", "subtype": "init"}), flush=True)
    reply = {"matched": n > 1, "confidence": 0.9, "reason": "turno %d %s" % (n, ",".join(kinds)),
             "actions": [] if n > 1 else [{"type": "look", "dx": -120, "dy": 0}]}
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False,
                      "result": "```json\n" + json.dumps(reply) + "\n```"}), flush=True)
"""


def test_claude_session_keeps_one_process_and_sends_images_inline(monkeypatch, tmp_path):
    import sys

    from engine.ai import claude_code

    script = tmp_path / "fake_claude.py"
    script.write_text(FAKE_CLAUDE, encoding="utf-8")
    monkeypatch.setattr(claude_code, "find_cli", lambda: "claude")
    starts = []

    def command(self, cli):
        starts.append(cli)
        return [sys.executable, str(script)], None

    monkeypatch.setattr(claude_code.ClaudeCodeProvider, "_session_command", command)
    p = claude_code.ClaudeCodeProvider()
    p.warm()
    try:
        ctx = AlignContext(1, 8, ["w"])
        c1 = p.compare(b"A", b"B", ctx, threading.Event(), 20)
        c2 = p.compare(b"A", b"C", ctx, threading.Event(), 20)
    finally:
        p.close()
    assert len(starts) == 1  # un solo arranque: la sesión sirve todos los intentos
    assert c1.actions == [{"type": "look", "dx": -120, "dy": 0}] and "text,image,image" in c1.reason
    assert c2.matched and "turno 2" in c2.reason
    assert p._session is None


def test_claude_session_cancel_kills_process(monkeypatch, tmp_path):
    import sys

    from engine.ai import claude_code

    script = tmp_path / "slow.py"
    script.write_text("import sys, time\nfor line in sys.stdin:\n    time.sleep(30)\n", encoding="utf-8")
    monkeypatch.setattr(claude_code, "find_cli", lambda: "claude")
    monkeypatch.setattr(claude_code.ClaudeCodeProvider, "_session_command",
                        lambda self, cli: ([sys.executable, str(script)], None))
    p = claude_code.ClaudeCodeProvider()
    cancel = threading.Event()
    threading.Timer(0.5, cancel.set).start()
    with pytest.raises(base.Cancelled):
        p.compare(b"A", b"B", AlignContext(1, 8, ["w"]), cancel, 20)
    assert p._session is not None and not p._session.alive()
    p.close()


def test_camera_only_reset_needs_no_ai():
    import io

    game = FakeGame()
    buf = io.BytesIO()
    game.view().save(buf, "JPEG", quality=90)
    anchor = buf.getvalue()
    game.pos = 0.4        # el personaje quedó algo más adelante (la escena se ve un 10 % más cerca)
    game.yaw = -140.0
    r = _fast_realigner(game, None, anchor)
    res = r.run()
    assert res.status == "aligned" and "Cámara como al empezar" in res.message
    assert abs(game.yaw) < 3 and r.ai_calls == 0


def test_player_resets_camera_every_loop_without_ai(monkeypatch):
    log = []
    player_mod = _fake_player_env(monkeypatch, log)
    calls = []

    class FakeRealigner:
        def __init__(self, provider, *a, **k):
            calls.append((provider, k.get("pre_look")))

        def run(self):
            from engine.ai.servo import RealignResult
            return RealignResult("aligned", 0, "ok")

    import engine.ai.servo as servo
    monkeypatch.setattr(servo, "Realigner", FakeRealigner)
    plan = player_mod.RealignPlan(provider=None, anchor=b"a", region=(0, 0, 10, 10), camera_each=True,
                                  net_look=500)
    steps = [{"type": "wait", "delay": 0, "seconds": 0}]
    p = player_mod.Player(steps, [], {"repeat": 3, "pause_between": 0}, None, lambda e: None, realign=plan)
    p._start_abort_listener = lambda: None
    assert p.run() == ("completed", None)
    assert calls == [(None, (0, 0)), (None, (-500, 0)), (None, (-500, 0))]
