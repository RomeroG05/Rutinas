"""Convierte los eventos crudos grabados en pasos legibles y editables.

Tipos de paso (todos llevan "id" y "delay" = segundos de espera antes del paso; los
grabados llevan además "rt" = segundo de la grabación en que ocurrieron, para el vídeo):
    move    {"path": [{"p": pos, "dt": s}, ...]}
    click   {"button": "left|right|middle", "pos": pos, "count": 1..3, "hold": s}
    drag    {"button": ..., "path": [{"p": pos, "dt": s}, ...]}
    scroll  {"pos": pos, "dx": int, "dy": int}
    text    {"text": str, "chars": [{"k": key, "mods": [...], "dt": s}] | None}
    key     {"key": key, "times": int}
    hotkey  {"keys": [key, ...], "times": int}
    wait    {"seconds": float}
    open_url {"url": str}
    launch  {"command": str}
"""
from __future__ import annotations

import math
import uuid

from .keys import MOD_ORDER, compose, key_id, modifier_group
from .platform_utils import IS_WINDOWS
from .screens import encode_point

CLICK_TOLERANCE = 6      # px: más que esto entre pulsar y soltar = arrastre
DOUBLE_CLICK_GAP = 0.5   # s
TEXT_GAP = 2.0           # s: una pausa mayor separa dos pasos de texto
REPEAT_GAP = 0.8         # s: pulsaciones iguales seguidas se agrupan
MIN_MOVE = 4             # px: movimientos menores se descartan
FIRST_DELAY_CAP = 1.0    # s: la espera inicial antes del primer paso


def new_id() -> str:
    return uuid.uuid4().hex[:10]


def _dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _path_length(pts) -> float:
    return sum(_dist(pts[i - 1], pts[i]) for i in range(1, len(pts)))


class _Builder:
    def __init__(self, monitors: list[dict]):
        self.mons = monitors
        self.steps: list[dict] = []
        self.last_t: float | None = None
        self.path: list[tuple] = []
        self.press: dict | None = None
        self.held: dict[str, dict] = {}
        self.text: dict | None = None

    # -- utilidades -------------------------------------------------------
    def enc(self, x, y):
        return encode_point(x, y, self.mons)

    def emit(self, step: dict, t_start: float, t_end: float) -> dict:
        if step["type"] != "text":
            self.text = None
        if self.last_t is None:
            delay = 0.3
        else:
            delay = max(0.0, t_start - self.last_t)
        if not self.steps:
            delay = min(delay, FIRST_DELAY_CAP)
        step["delay"] = round(delay, 3)
        step["id"] = new_id()
        step["rt"] = round(t_start, 3)  # momento de la grabación: sincroniza con el vídeo
        self.steps.append(step)
        self.last_t = t_end
        return step

    def _timed_path(self, pts):
        out, prev = [], pts[0][0]
        for t, x, y in pts:
            out.append({"p": self.enc(x, y), "dt": round(max(0.0, t - prev), 3)})
            prev = t
        return out

    # -- ratón ------------------------------------------------------------
    def flush_moves(self):
        pts = self.path
        self.path = []
        if len(pts) < 2:
            return
        xy = [(x, y) for _, x, y in pts]
        if _path_length(xy) < MIN_MOVE:
            return
        self.emit({"type": "move", "path": self._timed_path(pts)}, pts[0][0], pts[-1][0])

    def move(self, t, x, y):
        if self.press is not None:
            self.press["path"].append((t, x, y))
        else:
            self.path.append((t, x, y))

    def down(self, t, x, y, button):
        self.flush_moves()
        self.text = None
        self.press = {"t": t, "x": x, "y": y, "button": button, "path": [(t, x, y)]}

    def up(self, t, x, y, button):
        press = self.press
        if press is None or press["button"] != button:
            return
        self.press = None
        pts = press["path"] + [(t, x, y)]
        origin = (press["x"], press["y"])
        deviation = max(_dist(origin, (px, py)) for _, px, py in pts)
        if deviation <= CLICK_TOLERANCE:
            if self._merge_double_click(press, t):
                return
            step = self.emit({
                "type": "click", "button": button,
                "pos": self.enc(press["x"], press["y"]),
                "count": 1, "hold": round(min(t - press["t"], 10.0), 3),
            }, press["t"], t)
            step["_up"] = t
            step["_xy"] = origin
        else:
            self.emit({"type": "drag", "button": button, "path": self._timed_path(pts)}, press["t"], t)

    def _merge_double_click(self, press, t) -> bool:
        if not self.steps:
            return False
        idx = len(self.steps) - 1
        tiny_move = False
        last = self.steps[idx]
        if last["type"] == "move" and idx > 0:
            pts = [(p["p"]["x"], p["p"]["y"]) for p in last["path"]]
            if _dist(pts[0], pts[-1]) <= 10:
                tiny_move = True
                idx -= 1
                last = self.steps[idx]
        if (last["type"] == "click" and last["button"] == press["button"]
                and last.get("count", 1) < 3 and "_up" in last
                and press["t"] - last["_up"] <= DOUBLE_CLICK_GAP
                and _dist(last["_xy"], (press["x"], press["y"])) <= 8):
            last["count"] += 1
            last["_up"] = t
            if tiny_move:
                self.steps.pop()
            self.last_t = t
            return True
        return False

    def scroll(self, t, x, y, dx, dy):
        self.flush_moves()
        last = self.steps[-1] if self.steps else None
        if (last and last["type"] == "scroll" and t - last.get("_t", 0) < 0.6
                and _dist((last["pos"]["x"], last["pos"]["y"]), (x, y)) < 40):
            last["dx"] += int(dx)
            last["dy"] += int(dy)
            last["_t"] = t
            self.last_t = t
            return
        step = self.emit({"type": "scroll", "pos": self.enc(x, y), "dx": int(dx), "dy": int(dy)}, t, t)
        step["_t"] = t

    # -- teclado ----------------------------------------------------------
    def _repeatable(self, step: dict, t: float):
        last = self.steps[-1] if self.steps else None
        if last and last["type"] == step["type"] and t - last.get("_t", -10) < REPEAT_GAP:
            same = (last.get("key") == step.get("key")) if step["type"] == "key" else (last.get("keys") == step.get("keys"))
            if same:
                last["times"] += 1
                last["_t"] = t
                self.last_t = t
                return
        new = self.emit(step, t, t)
        new["_t"] = t

    def kdown(self, t, kd):
        group = modifier_group(kd)
        if group:
            if group not in self.held:
                self.held[group] = {"kd": kd, "used": False, "t": t}
            return
        for h in self.held.values():
            h["used"] = True

        self.flush_moves()
        name = kd.get("name")
        has_char = bool(kd.get("char"))
        printable = has_char or name == "space"
        cmd_mods = [g for g in self.held if g in ("ctrl", "alt", "cmd")]
        if printable and "altgr" in self.held:
            cmd_mods = []
        if (IS_WINDOWS and printable and has_char and {"ctrl", "alt"} <= set(self.held)
                and not (kd["char"].isascii() and kd["char"].isalnum())):
            cmd_mods = []  # AltGr en Windows llega como Ctrl+Alt

        if cmd_mods:
            keys = [{"name": m} for m in MOD_ORDER
                    if m in cmd_mods or (m == "shift" and "shift" in self.held)]
            keys.append(_clean_key(kd))
            self._repeatable({"type": "hotkey", "keys": keys, "times": 1}, t)
            return

        text_open = (self.text is not None and self.steps and self.steps[-1] is self.text
                     and t - self.text["_last"] < TEXT_GAP)
        if printable or (name == "backspace" and text_open):
            mods = [g for g in ("shift", "altgr") if g in self.held]
            entry = {"k": _clean_key(kd), "mods": mods}
            if text_open:
                entry["dt"] = round(t - self.text["_last"], 3)
                self.text["chars"].append(entry)
                self.text["_last"] = t
                self.last_t = t
            else:
                entry["dt"] = 0.0
                step = self.emit({"type": "text", "chars": [entry]}, t, t)
                step["_last"] = t
                self.text = step
            return

        if "shift" in self.held:
            self._repeatable({"type": "hotkey", "keys": [{"name": "shift"}, _clean_key(kd)], "times": 1}, t)
        else:
            self._repeatable({"type": "key", "key": _clean_key(kd), "times": 1}, t)

    def kup(self, t, kd):
        group = modifier_group(kd)
        if not group:
            return
        h = self.held.pop(group, None)
        if h and not h["used"] and group in ("cmd", "alt"):
            self.flush_moves()
            self._repeatable({"type": "key", "key": {"name": group}, "times": 1}, h["t"])

    # -- final ------------------------------------------------------------
    def finish(self) -> list[dict]:
        self.flush_moves()
        out = []
        for s in self.steps:
            if s["type"] == "text":
                s["text"] = text_from_chars(s["chars"])
            out.append({k: v for k, v in s.items() if not k.startswith("_")})
        return out


def _clean_key(kd: dict) -> dict:
    return {k: v for k, v in kd.items() if v is not None and v is not False}


def text_from_chars(chars: list[dict]) -> str:
    items = []
    for c in chars:
        k = c["k"]
        if k.get("name") == "space":
            items.append((" ", False))
        elif k.get("name") == "backspace":
            items.append(("\b", False))
        elif k.get("char"):
            items.append((k["char"], bool(k.get("dead"))))
    return compose(items)


def compile_events(events: list[dict], monitors: list[dict]) -> list[dict]:
    b = _Builder(monitors)
    for e in events:
        kind, t = e["k"], e["t"]
        if kind == "move":
            b.move(t, e["x"], e["y"])
        elif kind == "down":
            b.down(t, e["x"], e["y"], e["b"])
        elif kind == "up":
            b.up(t, e["x"], e["y"], e["b"])
        elif kind == "scroll":
            b.scroll(t, e["x"], e["y"], e["dx"], e["dy"])
        elif kind == "kdown":
            b.kdown(t, e["key"])
        elif kind == "kup":
            b.kup(t, e["key"])
    return b.finish()


LOOK_GAP = 0.25     # s sin mover el ratón: empieza otro tramo de cámara
LOOK_BUCKET = 0.008  # s: las lecturas del ratón se agrupan en tramos de 8 ms (125 por segundo)


def compile_game_events(events: list[dict], monitors: list[dict] | None = None) -> list[dict]:
    """Modo juego: cada pulsación y suelta con su momento exacto, y la cámara en relativo.

    Pasos que produce (todos instantáneos salvo los recorridos):
      key_down / key_up       {"key": {...}}
      mouse_down / mouse_up   {"button": "left"}
      wheel                   {"dx": 0, "dy": -1}
      look                    {"path": [{"dx", "dy", "dt"}, ...]}  movimiento relativo
      move                    {"path": [{"p", "dt"}, ...], "timed": true}  cursor libre
    «delay» es el tiempo desde que terminó el paso anterior.
    """
    steps: list[dict] = []
    prev_end = None
    motion = None
    motion_last = 0.0  # última lectura del ratón
    bucket_t = 0.0    # inicio del punto actual del recorrido
    keys_down: set[str] = set()
    buttons_down: set[str] = set()

    def emit(step, t):
        nonlocal prev_end
        close_motion()  # una acción real o un cambio de modo corta el recorrido
        step["id"] = new_id()
        # El primer paso espera lo mismo que tardaste en empezar (como mucho 1 s).
        wait = t - prev_end if prev_end is not None else min(t, FIRST_DELAY_CAP)
        step["delay"] = round(max(0.0, wait), 4)
        step["rt"] = round(t, 4)  # momento de la grabación: sincroniza con el vídeo
        steps.append(step)
        prev_end = t
        return step

    def close_motion():
        nonlocal motion, prev_end
        if motion is not None:
            prev_end = bucket_t
            motion = None

    for e in events:
        kind, t = e["k"], float(e["t"])
        if kind == "move" and monitors is not None:
            if motion is None or motion["type"] != "move" or t - motion_last > LOOK_GAP or len(motion["path"]) >= 20000:
                motion = emit({"type": "move", "timed": True, "path": []}, t)
                bucket_t = t
            motion["path"].append({"p": encode_point(e["x"], e["y"], monitors), "dt": round(t - bucket_t, 4)})
            bucket_t = t
            motion_last = t
            continue
        if kind == "rel":
            dx, dy = int(e["dx"]), int(e["dy"])
            if not dx and not dy:
                continue
            if motion is not None and (motion["type"] != "look" or t - motion_last > LOOK_GAP):
                close_motion()
            if motion is None:
                motion = emit({"type": "look", "path": []}, t)
                motion["path"].append({"dx": dx, "dy": dy, "dt": 0.0})
                bucket_t = t
            elif monitors is None and t - bucket_t < LOOK_BUCKET:
                motion["path"][-1]["dx"] += dx
                motion["path"][-1]["dy"] += dy
            else:
                motion["path"].append({"dx": dx, "dy": dy, "dt": round(t - bucket_t, 4)})
                bucket_t = t
            motion_last = t
            continue
        pos = {"pos": encode_point(e["x"], e["y"], monitors)} if monitors is not None and e.get("cursor") else {}
        if kind == "kdown":
            kid = key_id(e["key"])
            if kid in keys_down:
                continue  # repetición automática de una tecla mantenida
            keys_down.add(kid)
            emit({"type": "key_down", "key": _clean_key(e["key"])}, t)
        elif kind == "kup":
            kid = key_id(e["key"])
            if kid not in keys_down:
                continue  # se pulsó antes de empezar a grabar
            keys_down.discard(kid)
            emit({"type": "key_up", "key": _clean_key(e["key"])}, t)
        elif kind == "down":
            if e["b"] in buttons_down:
                continue
            buttons_down.add(e["b"])
            emit({"type": "mouse_down", "button": e["b"], **pos}, t)
        elif kind == "up":
            if e["b"] not in buttons_down:
                continue
            buttons_down.discard(e["b"])
            emit({"type": "mouse_up", "button": e["b"], **pos}, t)
        elif kind == "scroll":
            emit({"type": "wheel", "dx": int(e["dx"]), "dy": int(e["dy"]), **pos}, t)
    close_motion()
    return steps


def step_duration(step: dict, speed: float = 1.0) -> float:
    """Duración aproximada de un paso (incluida su espera previa)."""
    speed = speed or 1.0
    d = float(step.get("delay", 0)) / speed
    t = step.get("type")
    if t in ("move", "drag", "look"):
        d += sum(float(p.get("dt", 0)) for p in step.get("path", [])) / speed
    elif t == "click":
        d += float(step.get("hold", 0.05)) / speed
    elif t == "text":
        chars = step.get("chars")
        if chars:
            d += sum(float(c.get("dt", 0)) for c in chars) / speed
        else:
            d += len(step.get("text", "")) * 0.03
    elif t == "wait":
        d += float(step.get("seconds", 0))
    elif t in ("key", "hotkey"):
        d += 0.06 * int(step.get("times", 1))
    elif t == "scroll":
        d += 0.02 * (abs(int(step.get("dx", 0))) + abs(int(step.get("dy", 0))))
    return d


def routine_duration(steps: list[dict], speed: float = 1.0) -> float:
    return round(sum(step_duration(s, speed) for s in steps), 2)
