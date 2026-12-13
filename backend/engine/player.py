"""Reproducción de rutinas."""
from __future__ import annotations

import logging
import os
import shlex
import subprocess
import threading
import time
import webbrowser
from dataclasses import dataclass, field
from typing import Callable

from .hotkeys import ComboTracker, Hotkey
from .gameinput import GameOutput, mouse_button, precise_timer
from .keys import dict_to_key, key_id, key_to_dict
from .platform_utils import IS_LINUX, IS_WINDOWS
from .screens import PointMapper, get_monitors, locate

log = logging.getLogger("engine")

MAX_DELAY = 600.0  # s, tope de seguridad para una espera grabada
# Pasos del modo juego: se ejecutan con horario absoluto para no acumular desfase.
GAME_STEPS = ("key_down", "key_up", "mouse_down", "mouse_up", "wheel", "look")


class Aborted(Exception):
    pass


DEFAULT_OPTIONS = {
    "repeat": 1,           # 0 = sin fin
    "speed": 1.0,
    "monitor": "auto",     # "auto" o índice de monitor
    "only": False,         # con un monitor elegido: omitir lo que ocurrió en los demás
    "coords": "auto",
    "moves": True,
    "pause_between": 1.0,  # s entre repeticiones
    "start_delay": 0.0,    # s adicionales en la cuenta atrás de esta rutina
    # Modo juegos: dejar la cámara igual que al empezar antes de cada vuelta (en local, sin IA)
    "cam_reset": True,
    "cursor_recovery": False,
    # Retorno automático al mismo sitio con IA (modo juegos)
    "ai_return": False,
    "ai_clicks": False,
    "ai_each": False,      # antes de cada vuelta (si no, solo antes de la primera)
    "ai_provider": "claude",
}


def normalize_options(raw: dict | None) -> dict:
    o = dict(DEFAULT_OPTIONS)
    if raw:
        o.update({k: v for k, v in raw.items() if k in DEFAULT_OPTIONS})
    try:
        o["repeat"] = max(0, min(int(o["repeat"]), 100000))
    except (TypeError, ValueError):
        o["repeat"] = 1
    try:
        o["speed"] = min(max(float(o["speed"]), 0.1), 10.0)
    except (TypeError, ValueError):
        o["speed"] = 1.0
    try:
        o["pause_between"] = min(max(float(o["pause_between"]), 0.0), 3600.0)
    except (TypeError, ValueError):
        o["pause_between"] = 1.0
    try:
        o["start_delay"] = min(max(0.0, float(o["start_delay"])), 30.0)
    except (TypeError, ValueError, OverflowError):
        o["start_delay"] = 0.0
    o["moves"] = bool(o["moves"])
    if o["coords"] not in ("auto", "smart", "proportional", "absolute"):
        o["coords"] = "auto"
    if o["monitor"] not in ("auto", None, ""):
        try:
            o["monitor"] = int(o["monitor"])
        except (TypeError, ValueError):
            o["monitor"] = "auto"
    if o["monitor"] in (None, ""):
        o["monitor"] = "auto"
    o["only"] = bool(o["only"]) and o["monitor"] != "auto"
    o["cam_reset"] = bool(o["cam_reset"])
    o["cursor_recovery"] = bool(o["cursor_recovery"])
    o["ai_return"] = bool(o["ai_return"])
    o["ai_clicks"] = bool(o["ai_clicks"])
    o["ai_each"] = bool(o["ai_each"])
    if o["ai_provider"] not in ("claude", "gemini", "codex"):
        o["ai_provider"] = "claude"
    return o


@dataclass
class RealignPlan:
    """Todo lo que necesita el retorno al inicio, ya resuelto (sin Django).

    - Cámara (local, sin IA): antes de cada vuelta si `camera_each`.
    - IA (posición del personaje): si hay `provider`; antes de la 1.ª vuelta o de todas (`each`)."""
    provider: object                  # engine.ai.VisionAgentProvider o None (solo cámara)
    anchor: bytes                     # captura de referencia (JPEG)
    region: tuple[int, int, int, int]  # zona de la pantalla a comparar
    each: bool = False
    max_attempts: int = 8
    timeout: float = 120.0
    allowed_keys: list[str] = field(default_factory=list)
    look_hint: str = ""
    vision: object = None             # engine.ai.vision.Vision (None sin numpy): cámara en local
    calib: object = None              # engine.ai.vision.Calibration, se mejora en cada uso
    net_look: int = 0                 # giro horizontal neto de una vuelta (cuentas)
    camera_each: bool = False         # restablecer la cámara antes de cada vuelta


class Player:
    def __init__(self, steps: list[dict], screens: list[dict], options: dict, abort_key: Hotkey | None,
                 on_progress: Callable[[dict], None], realign: RealignPlan | None = None, visual_clicks=None):
        self.realign = realign
        self.visual_clicks = visual_clicks
        self._click_offset = (0, 0)
        self.notes: list[str] = []  # avisos para el resultado (p. ej. el retorno con IA no lo logró)
        self.steps = steps
        self.screens = screens
        self.opt = normalize_options(options)
        self.abort_key = abort_key
        self.on_progress = on_progress
        self._abort = threading.Event()
        self._listener = None
        self._pressed_keys: list = []
        self._pressed_buttons: list = []
        self.iterations_done = 0

    # -- control ----------------------------------------------------------
    def abort(self):
        self._abort.set()

    @property
    def aborted(self) -> bool:
        return self._abort.is_set()

    def _wait(self, seconds: float):
        if seconds <= 0:
            if self._abort.is_set():
                raise Aborted()
            return
        if self._abort.wait(min(seconds, MAX_DELAY)):
            raise Aborted()

    def _wait_until(self, deadline: float):
        """Espera hasta un instante exacto (precisión de ~1 ms)."""
        while True:
            rem = deadline - time.perf_counter()
            if rem <= 0:
                if self._abort.is_set():
                    raise Aborted()
                return
            if rem > 0.002:
                if self._abort.wait(min(rem - 0.0015, MAX_DELAY)):
                    raise Aborted()
            else:
                time.sleep(0)  # último tramo: espera activa

    def _scaled(self, seconds) -> float:
        return float(seconds or 0) / self.opt["speed"]

    def _start_abort_listener(self):
        from pynput import keyboard

        combo = ComboTracker()

        def on_press(key, *args):
            if args and args[-1] is True:  # tecla inyectada por nosotros
                return
            kd = key_to_dict(key)
            combo.press(kd)
            if combo.matches(kd, self.abort_key):
                self._abort.set()

        def on_release(key, *args):
            if args and args[-1] is True:
                return
            combo.release(key_to_dict(key))

        self._listener = keyboard.Listener(on_press=on_press, on_release=on_release)
        self._listener.start()

    def _release_all(self):
        for k in reversed(self._pressed_keys):
            try:
                self.kb.release(k)
            except Exception:
                pass
        self._pressed_keys.clear()
        for b in self._pressed_buttons:
            try:
                self.mouse.release(b)
            except Exception:
                pass
        self._pressed_buttons.clear()
        self._release_game_keys()

    def _release_game_keys(self):
        for kd, k in list(getattr(self, "_game_keys", {}).values()):
            try:
                self.out.key(kd, False, k)
            except Exception:
                pass
        if hasattr(self, "_game_keys"):
            self._game_keys.clear()
        for name in list(getattr(self, "_game_buttons", ())):
            try:
                self.out.button(name, False)
            except Exception:
                pass
        if hasattr(self, "_game_buttons"):
            self._game_buttons.clear()
        self._click_offset = (0, 0)

    # -- ejecución --------------------------------------------------------
    def run(self) -> tuple[str, str | None]:
        """Devuelve (estado, error): completed | stopped | error."""
        from pynput import keyboard, mouse

        self.kb = keyboard.Controller()
        self.mouse = mouse.Controller()
        self.Button = mouse.Button
        self.out = GameOutput(self.kb, self.mouse)
        self._game_keys: dict[str, tuple] = {}
        self._game_buttons: set[str] = set()
        current = get_monitors()
        self.only = self.opt["only"] and isinstance(self.opt["monitor"], int) and self.opt["monitor"] < len(current)
        # «Solo esta pantalla»: cada paso va a su monitor equivalente y se omiten los que
        # no caen en el elegido. Si no, «Todo en esta pantalla» lleva todos los pasos a él.
        self.mapper = PointMapper(self.screens, current, self.opt["coords"],
                                  "auto" if self.only else self.opt["monitor"])
        self._focus_outside = False
        try:
            self._start_abort_listener()
        except Exception as exc:  # pragma: no cover
            log.warning("No se pudo activar la tecla de parada: %s", exc)

        repeat = self.opt["repeat"]
        total = len(self.steps)
        timer = precise_timer().__enter__()
        try:
            iteration = 0
            while repeat == 0 or iteration < repeat:
                iteration += 1
                if iteration > 1:
                    self.on_progress({"iteration": iteration, "step_index": -1, "phase": "pause"})
                    self._wait(self.opt["pause_between"])
                if self.realign is not None and (iteration == 1 or self.realign.each or self.realign.camera_each):
                    self._return_to_origin(iteration)
                self._focus_outside = False
                clock = time.perf_counter()  # momento en que «debería» ir la rutina
                for i, step in enumerate(self.steps):
                    self.on_progress({"iteration": iteration, "step_index": i, "step_total": total,
                                      "step_id": step.get("id"), "phase": "step"})
                    start = clock + min(self._scaled(step.get("delay", 0)), MAX_DELAY)
                    self._wait_until(start)
                    self._step_start = start
                    if self._keep(step):
                        self._exec(step)
                    if step.get("type") in GAME_STEPS or step.get("timed"):
                        # Horario fijo: los pequeños retrasos no se acumulan.
                        clock = self._step_start + self._scaled(sum(float(p.get("dt", 0)) for p in step.get("path") or []))
                    else:
                        clock = time.perf_counter()
                # Al terminar cada vuelta no queda ninguna tecla ni botón pulsado.
                self._release_all()
                self.iterations_done = iteration
            return "completed", None
        except Aborted:
            return "stopped", None
        except Exception as exc:
            log.exception("Error al reproducir")
            return "error", str(exc)
        finally:
            self._release_all()
            timer.__exit__(None, None, None)
            self.out.close()
            if self._listener is not None:
                try:
                    self._listener.stop()
                except Exception:
                    pass

    # -- retorno al punto de inicio con IA ---------------------------------------
    def _return_to_origin(self, iteration: int) -> None:
        from .ai.servo import Realigner
        from .video import grab_image

        plan = self.realign
        self._release_all()  # nada pulsado mientras la IA mira

        def progress(data: dict):
            self.on_progress({"iteration": iteration, "step_index": -1, **data})

        # Desde la 2.ª vuelta se sabe cuánto giró la cámara: se deshace de golpe antes de mirar.
        pre_look = (-plan.net_look, 0) if iteration > 1 and plan.net_look else (0, 0)
        use_ai = plan.provider is not None and (iteration == 1 or plan.each)
        result = Realigner(
            plan.provider if use_ai else None, self.out, lambda: grab_image(plan.region, 1280), plan.anchor, plan.allowed_keys,
            max_attempts=plan.max_attempts, timeout=plan.timeout, cancel=self._abort, on_progress=progress,
            look_hint=plan.look_hint, vision=plan.vision, calib=plan.calib, pre_look=pre_look,
        ).run()
        self._release_all()
        if result.status == "cancelled":
            raise Aborted()
        if result.status != "aligned":
            what = "Retorno con IA" if use_ai else "Cámara"
            note = f"{what}: {result.message}"  # una sola vez aunque pase en muchas vueltas
            log.info(note)
            if note not in self.notes:
                self.notes.append(note)
        progress({"phase": "realign", "realign": {
            "attempt": result.attempts, "max": plan.max_attempts,
            "provider": getattr(plan.provider, "label", "") if use_ai else "",
            "state": result.status, "message": result.message[:200]}})

    def _on_target(self, p: dict) -> bool:
        return self.mapper._dest_index(int(p.get("m", 0))) == self.opt["monitor"]

    def _keep(self, s: dict) -> bool:
        """Con «solo esta pantalla», decide si el paso se ejecuta."""
        if not self.only:
            return True
        t = s.get("type")
        point = None
        if t in ("click", "scroll", "mouse_down", "wheel"):
            point = s.get("pos")
        elif t == "mouse_up" and s.get("pos") is not None:
            return s.get("button", "left") in self._game_buttons
        elif t == "drag":
            path = s.get("path") or []
            point = path[0]["p"] if path else None
        if point is not None:
            # Tras un clic en otra pantalla, lo que se teclea iba a una ventana de esa pantalla.
            self._focus_outside = not self._on_target(point)
            return not self._focus_outside
        if t == "key_up" and key_id(s["key"]) in self._game_keys:
            return True  # soltar aunque el foco haya cambiado durante la pulsación
        if t in ("text", "key", "hotkey", "key_down", "key_up"):
            return not self._focus_outside
        return True

    # -- modo juego -----------------------------------------------------------
    def _do_key_down(self, s):
        kd = s["key"]
        k = dict_to_key(kd)
        self.out.key(kd, True, k)
        self._game_keys[key_id(kd)] = (kd, k)

    def _do_key_up(self, s):
        kd = s["key"]
        self.out.key(kd, False, dict_to_key(kd))
        self._game_keys.pop(key_id(kd), None)

    def _do_mouse_down(self, s):
        name = s.get("button") or "left"
        target = None
        if "pos" in s:
            x, y = self._mapped_cursor(s["pos"])
            target = self._click_position(s, (x, y))
            if target != (x, y):
                before = time.perf_counter()
                self.out.move_absolute(*target)
                self._wait(0.025)  # el juego puede actualizar el control bajo el cursor en el siguiente fotograma
                self._step_start += time.perf_counter() - before
            if name == "left":
                self._click_offset = target[0] - x, target[1] - y
        self.out.button(name, True, target)
        self._game_buttons.add(name)

    def _do_mouse_up(self, s):
        name = s.get("button") or "left"
        target = None
        if "pos" in s and (not self.only or self._on_target(s["pos"])):
            target = self._mapped_cursor(s["pos"])
        self.out.button(name, False, target)
        self._game_buttons.discard(name)
        if name == "left":
            self._click_offset = (0, 0)

    def _do_wheel(self, s):
        if "pos" in s:
            self.out.move_absolute(*self._mapped_cursor(s["pos"]))
        self.out.wheel(int(s.get("dx", 0)), int(s.get("dy", 0)))

    def _do_look(self, s):
        """Mueve la cámara: cada tramo en su momento exacto, en relativo."""
        t = self._step_start
        for p in s.get("path") or []:
            t += self._scaled(p.get("dt", 0))
            self._wait_until(t)
            self.out.move_relative(int(p.get("dx", 0)), int(p.get("dy", 0)))

    def _button(self, name):
        return mouse_button(self.Button, name)

    def _mapped_cursor(self, pos) -> tuple[int, int]:
        x, y = self.mapper.map(pos)
        dx, dy = self._click_offset
        return x + dx, y + dy

    def _goto(self, pos):
        self.mouse.position = self._mapped_cursor(pos)

    def _click_position(self, step, position: tuple[int, int]) -> tuple[int, int]:
        if (self.visual_clicks is None or step.get("button", "left") != "left" or "rt" not in step
                or self._game_keys or self._game_buttons):
            return position

        from .ai.base import Cancelled, ProviderError

        x, y = position
        mon = self.mapper.cur[locate(x, y, self.mapper.cur)]
        region = (mon["x"], mon["y"], mon["width"], mon["height"])
        before = time.perf_counter()
        try:
            target = self.visual_clicks.locate(step, (x, y), region, self._abort,
                                              lambda: self.on_progress({"phase": "click_check"}))
        except Cancelled as exc:
            raise Aborted() from exc
        except (ProviderError, OSError) as exc:
            raise ProviderError(f"Se detuvo antes del clic de {step['rt']:.2f} s: {exc}") from exc
        self._wait(0)
        self._step_start += time.perf_counter() - before
        return target

    def _exec(self, s: dict):
        t = s.get("type")
        fn = getattr(self, f"_do_{t}", None)
        if fn is None:
            log.warning("Paso desconocido: %s", t)
            return
        fn(s)

    def _do_move(self, s):
        path = s.get("path") or []
        if self.only:  # solo los puntos de la pantalla elegida, conservando el tiempo
            kept, acc = [], 0.0
            for p in path:
                acc += float(p.get("dt", 0))
                if self._on_target(p["p"]):
                    kept.append({**p, "dt": acc})
                    acc = 0.0
            path = kept
        if s.get("timed"):
            t = self._step_start
            for i, p in enumerate(path):
                t += self._scaled(p.get("dt", 0))
                if not self.opt["moves"] and i < len(path) - 1:
                    continue
                self._wait_until(t)
                self.out.move_absolute(*self._mapped_cursor(p["p"]))
            return
        if not self.opt["moves"]:
            self._wait(self._scaled(sum(float(p.get("dt", 0)) for p in path)))
            if path:
                self._goto(path[-1]["p"])
            return
        for p in path:
            self._wait(self._scaled(p.get("dt", 0)))
            self._goto(p["p"])

    def _do_click(self, s):
        self.mouse.position = self._click_position(s, self._mapped_cursor(s["pos"]))
        self._wait(0.02)
        btn = self._button(s.get("button"))
        count = max(1, int(s.get("count", 1)))
        if count > 1:
            self.mouse.click(btn, count)
            return
        self.mouse.press(btn)
        self._pressed_buttons.append(btn)
        try:
            self._wait(min(max(self._scaled(s.get("hold", 0.05)), 0.02), 10.0))
        finally:
            self.mouse.release(btn)
            self._pressed_buttons.remove(btn)

    def _do_drag(self, s):
        path = s.get("path") or []
        if not path:
            return
        btn = self._button(s.get("button"))
        self._goto(path[0]["p"])
        self._wait(0.03)
        self.mouse.press(btn)
        self._pressed_buttons.append(btn)
        try:
            for p in path[1:]:
                self._wait(max(self._scaled(p.get("dt", 0)), 0.005))
                self._goto(p["p"])
            self._wait(0.03)
        finally:
            self.mouse.release(btn)
            self._pressed_buttons.remove(btn)

    def _do_scroll(self, s):
        self._goto(s["pos"])
        dx, dy = int(s.get("dx", 0)), int(s.get("dy", 0))
        for _ in range(max(abs(dx), abs(dy))):
            self.mouse.scroll((dx > 0) - (dx < 0) if dx else 0, (dy > 0) - (dy < 0) if dy else 0)
            self._wait(0.02)
            dx -= (dx > 0) - (dx < 0)
            dy -= (dy > 0) - (dy < 0)

    def _tap(self, key_obj):
        self.kb.press(key_obj)
        self._pressed_keys.append(key_obj)
        self.kb.release(key_obj)
        self._pressed_keys.remove(key_obj)

    def _press_combo(self, keys: list):
        if IS_LINUX and self.out.has_keycodes:
            # Linux: por código físico (uinput o XTest), sin remapear keysyms con pynput.
            pressed = []
            try:
                for kd in keys:
                    self.out.key(kd, True)
                    pressed.append(kd)
                    self._game_keys[key_id(kd)] = (kd, None)
                    time.sleep(0.01)
            finally:
                for kd in reversed(pressed):
                    self.out.key(kd, False)
                    self._game_keys.pop(key_id(kd), None)
            return
        objs = [k for k in (dict_to_key(kd) for kd in keys) if k is not None]
        for k in objs:
            self.kb.press(k)
            self._pressed_keys.append(k)
            time.sleep(0.01)
        for k in reversed(objs):
            self.kb.release(k)
            self._pressed_keys.remove(k)

    def _do_text(self, s):
        chars = s.get("chars")
        if chars:
            for c in chars:
                self._wait(min(self._scaled(c.get("dt", 0)), 1.5))
                mods = [{"name": "shift"} if m == "shift" else {"name": "alt_gr"} for m in c.get("mods", [])]
                self._press_combo(mods + [c["k"]])
            return
        text = s.get("text", "")
        for ch in text:
            self._wait(0.025 / max(self.opt["speed"], 0.1))
            if ch == "\n":
                self._tap(dict_to_key({"name": "enter"}))
            else:
                self.kb.type(ch)

    def _do_key(self, s):
        for n in range(max(1, int(s.get("times", 1)))):
            if n:
                self._wait(0.05)
            self._press_combo([s["key"]])

    def _do_hotkey(self, s):
        for n in range(max(1, int(s.get("times", 1)))):
            if n:
                self._wait(0.08)
            self._press_combo(s.get("keys") or [])

    def _do_wait(self, s):
        self._wait(float(s.get("seconds", 0)))

    def _do_open_url(self, s):
        url = (s.get("url") or "").strip()
        if not url:
            return
        if "://" not in url:
            url = "https://" + url
        webbrowser.open(url, new=2)

    def _do_launch(self, s):
        cmd = (s.get("command") or "").strip()
        if not cmd:
            return
        if IS_WINDOWS:
            if os.path.exists(cmd.strip('"')):
                os.startfile(cmd.strip('"'))  # type: ignore[attr-defined]
            else:
                # «start» busca también en las rutas registradas de apps (chrome, notepad...)
                subprocess.Popen(f'start "" {cmd}', shell=True)
        else:
            if os.path.exists(os.path.expanduser(cmd)) and not os.access(os.path.expanduser(cmd), os.X_OK):
                subprocess.Popen(["xdg-open", os.path.expanduser(cmd)], start_new_session=True)
            else:
                try:
                    subprocess.Popen(shlex.split(cmd), start_new_session=True,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except FileNotFoundError:
                    subprocess.Popen(cmd, shell=True, start_new_session=True,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
