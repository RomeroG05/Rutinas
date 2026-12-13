"""Estado global del motor: una sola grabación o reproducción a la vez."""
from __future__ import annotations

import json
import logging
import threading
import time

from django.db import close_old_connections, connection
from django.utils import timezone

from engine.compiler import compile_events, compile_game_events, routine_duration, step_duration
from engine.hotkeys import GlobalHotkeyListener, HotkeyError, parse_hotkey
from engine.platform_utils import engine_error, platform_key, system_info
from engine.player import Player, RealignPlan, normalize_options
from engine.recorder import Recorder
from engine.screens import get_monitors
from engine import sounds, video

from . import media

log = logging.getLogger("engine")


class EngineBusy(Exception):
    pass


class EngineUnavailable(Exception):
    pass


def _db_thread(fn):
    """Ejecuta fn con una conexión de BD propia del hilo y la cierra después."""
    def wrapper(*args, **kwargs):
        close_old_connections()
        try:
            return fn(*args, **kwargs)
        finally:
            connection.close()
    return wrapper


class Runtime:
    def __init__(self):
        self._lock = threading.RLock()
        self.state = "idle"          # idle | countdown | recording | playing
        self.mode: str | None = None  # record | play
        self.countdown_until = 0.0
        self._cancel = threading.Event()
        self.recorder: Recorder | None = None
        self.player: Player | None = None
        self.record_name = ""
        self.record_screens: list[dict] = []
        self.record_monitor: int | None = None
        self.record_mode = "normal"
        self.sounds = True
        self.routine_id: int | None = None
        self.routine_name = ""
        self.run_id: int | None = None
        self.progress: dict = {}
        self.play_options: dict = {}
        self.play_started = 0.0
        self.iteration_length = 0.0
        self.result_seq = 0
        self.last_result: dict | None = None
        self.video: video.FrameRecorder | None = None
        self.media_dir = None  # carpeta temporal de la grabación en curso

    # -- utilidades -------------------------------------------------------
    def _ensure_ready(self):
        info = system_info()
        if not info["engine_ready"]:
            first = next((w for w in info["warnings"] if w["level"] == "error"), None)
            raise EngineUnavailable(first["text"] if first else "El motor no está disponible.")

    def _finish(self, result: dict):
        with self._lock:
            self.state = "idle"
            self.mode = None
            self.recorder = None
            self.player = None
            self.progress = {}
            self.result_seq += 1
            result["seq"] = self.result_seq
            result["at"] = time.time()
            self.last_result = result

    @staticmethod
    def _key(spec: str, fallback: str | None = None):
        try:
            return parse_hotkey(spec)
        except HotkeyError:
            return parse_hotkey(fallback) if fallback else None

    # -- atajo global para empezar a grabar -------------------------------
    def start_hotkeys(self):
        """Activa el atajo global para empezar a grabar (si el motor funciona)."""
        if engine_error():
            return
        _db_thread(self.reload_hotkeys)()
        try:
            self._global = GlobalHotkeyListener(self._on_global_key)
            self._global.start()
        except Exception as exc:  # pragma: no cover
            log.warning("No se pudo activar el atajo para grabar: %s", exc)

    def reload_hotkeys(self):
        from .models import AppSettings

        s = AppSettings.load()
        self.start_hotkey = self._key(s.start_record_key) if s.start_record_key else None
        self.ignore_hotkeys = [h for h in (self.start_hotkey, self._key(s.abort_play_key)) if h]

    def pause_hotkeys(self, seconds: float):
        """Silencia el atajo global un rato (mientras se elige una tecla nueva en Ajustes)."""
        self._hotkeys_paused_until = time.time() + max(0.0, min(float(seconds), 120.0))

    def _on_global_key(self, kd, tracker):
        hk = getattr(self, "start_hotkey", None)
        if time.time() < getattr(self, "_hotkeys_paused_until", 0):
            return
        if hk is None or self.state != "idle" or not tracker.matches(kd, hk):
            return
        threading.Thread(target=_db_thread(self._start_from_hotkey), daemon=True).start()

    def _start_from_hotkey(self):
        from .models import AppSettings, Routine

        s = AppSettings.load()
        try:
            self.start_recording(f"Rutina {Routine.objects.count() + 1}", None, s.record_monitor, s.record_mode)
        except Exception as exc:
            log.info("No se pudo empezar a grabar con el atajo: %s", exc)

    def status(self) -> dict:
        with self._lock:
            data = {
                "state": self.state,
                "mode": self.mode,
                "countdown": max(0.0, round(self.countdown_until - time.time(), 2)) if self.state == "countdown" else 0,
                "last_result": self.last_result,
            }
            if self.mode == "record":
                data["record"] = {
                    "name": self.record_name,
                    "events": self.recorder.count if self.recorder else 0,
                    "elapsed": round(self.recorder.elapsed(), 1) if self.recorder else 0,
                    "monitor": self.record_monitor,
                    "mode": getattr(self, "record_mode", "normal"),
                    "video": self.video is not None,
                }
            elif self.mode == "play":
                data["play"] = {
                    "routine_id": self.routine_id,
                    "routine_name": self.routine_name,
                    "options": self.play_options,
                    "elapsed": round(time.time() - self.play_started, 1) if self.play_started else 0,
                    "iteration_length": self.iteration_length,
                    **self.progress,
                }
            return data

    def _countdown(self, seconds: float) -> bool:
        """Espera la cuenta atrás; False si se canceló."""
        self.countdown_until = time.time() + seconds
        return not self._cancel.wait(seconds)

    # -- grabación --------------------------------------------------------
    def start_recording(self, name: str, countdown: int | None = None, monitor: int | None = None,
                        mode: str = "normal"):
        from .models import AppSettings

        self._ensure_ready()
        settings = AppSettings.load()
        seconds = settings.countdown if countdown is None else max(0, min(int(countdown), 30))
        with self._lock:
            if self.state != "idle":
                raise EngineBusy("Ya hay una grabación o reproducción en marcha.")
            self.state = "countdown"
            self.mode = "record"
            self.record_name = (name or "").strip()[:120] or "Rutina sin nombre"
            self._cancel.clear()
            self.countdown_until = time.time() + seconds
        stop_key = self._key(settings.stop_record_key, "f9")
        self.sounds = settings.sounds
        self.record_monitor = monitor
        self.record_mode = mode if mode in ("game", "cursor") else "normal"
        threading.Thread(target=self._record_thread, args=(seconds, stop_key), daemon=True).start()

    def _sound(self, name: str):
        if getattr(self, "sounds", True):
            sounds.play(name)

    def _record_thread(self, seconds: int, stop_key):
        if not self._countdown(seconds):
            self._finish({"kind": "record", "status": "cancelled", "message": "Grabación cancelada."})
            return
        try:
            screens = get_monitors()
            area = None
            mon = self.record_monitor
            if mon is not None and 0 <= mon < len(screens) and len(screens) > 1:
                m = screens[mon]
                area = (m["x"], m["y"], m["width"], m["height"])
            else:
                self.record_monitor = None
            rec = Recorder(stop_key, on_stop_hotkey=lambda: self.stop_recording(via="hotkey"), area=area,
                           game=self.record_mode != "normal", game_cursor=self.record_mode == "cursor",
                           ignore=[h for h in getattr(self, "ignore_hotkeys", []) if h != stop_key])
            with self._lock:
                if self._cancel.is_set():
                    raise RuntimeError("cancelled")
                self.record_screens = screens
                self.recorder = rec
                self.state = "recording"
            rec.start()
            self._start_media(rec, screens, area)
            self._sound("start")
        except Exception as exc:
            if str(exc) == "cancelled":
                self._finish({"kind": "record", "status": "cancelled", "message": "Grabación cancelada."})
            else:
                log.exception("No se pudo iniciar la grabación")
                self._finish({"kind": "record", "status": "error", "message": f"No se pudo grabar: {exc}"})

    # -- vídeo y captura de referencia --------------------------------------
    @staticmethod
    def _monitor_at(screens: list[dict], x: int, y: int) -> dict:
        for m in screens:
            if m["x"] <= x < m["x"] + m["width"] and m["y"] <= y < m["y"] + m["height"]:
                return m
        return next((m for m in screens if m.get("primary")), screens[0])

    def _start_media(self, rec: Recorder, screens: list[dict], area):
        """Captura de referencia (para la IA) y vídeo de la grabación. Nunca impide grabar."""
        from .models import AppSettings

        if not screens or video.available():
            return
        folder = media.new_session_dir()
        self.media_dir = folder
        region = None
        try:
            x, y = self._cursor()
            focus = self._monitor_at(screens, x, y)
            if area is not None:
                focus = self._monitor_at(screens, area[0], area[1])
            region = (focus["x"], focus["y"], focus["width"], focus["height"])
            folder.mkdir(parents=True, exist_ok=True)
            (folder / video.ANCHOR_FILE).write_bytes(video.grab_jpeg(region, 1280, 85))
            (folder / "anchor.json").write_text(json.dumps({"region": region, "monitor": screens.index(focus)}),
                                                encoding="utf-8")
        except Exception as exc:
            log.warning("No se pudo guardar la captura de referencia: %s", exc)
        quality = video.QUALITIES.get(AppSettings.load().video_quality)
        if quality is None:  # vídeo desactivado en Ajustes
            return
        if area is not None:
            vregion = area
        elif self.record_mode != "normal":
            vregion = region  # el monitor donde está el juego
        else:
            xs = [m["x"] for m in screens] + [m["x"] + m["width"] for m in screens]
            ys = [m["y"] for m in screens] + [m["y"] + m["height"] for m in screens]
            vregion = (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
        if not vregion:
            return
        try:
            self.video = video.FrameRecorder(folder, tuple(vregion), quality, rec._t0, rec.probe)
            self.video.start()
        except Exception as exc:
            log.warning("No se pudo grabar el vídeo: %s", exc)
            self.video = None

    @staticmethod
    def _cursor() -> tuple[int, int]:
        try:
            from pynput import mouse

            x, y = mouse.Controller().position
            return int(x), int(y)
        except Exception:
            return 0, 0

    def _stop_media(self, keep: bool):
        vid, self.video = self.video, None
        if vid is not None:
            try:
                vid.stop()
            except Exception as exc:
                log.warning("Error al cerrar el vídeo: %s", exc)
        folder, self.media_dir = self.media_dir, None
        if not keep:
            media.discard(folder)
        return folder

    def stop_recording(self, via: str = "ui"):
        with self._lock:
            if self.mode != "record":
                return
            if self.state == "countdown":
                self._cancel.set()
                return
            rec = self.recorder
            self.recorder = None
            if rec is None:
                return
            self.state = "saving"
        events = rec.stop(trim_ui_click=(via == "ui"))
        self._sound("stop")
        folder = self._stop_media(keep=True)
        _db_thread(self._save_recording)(events, folder)

    def cancel_recording(self):
        with self._lock:
            if self.mode != "record":
                return
            self._cancel.set()
            rec = self.recorder
            self.recorder = None
        if rec is not None:
            rec.stop()
            self._stop_media(keep=False)
            self._sound("stop")
            self._finish({"kind": "record", "status": "cancelled", "message": "Grabación descartada."})

    def _save_recording(self, events: list[dict], folder=None):
        from .models import Routine

        try:
            if self.record_mode != "normal":
                steps = compile_game_events(events, self.record_screens if self.record_mode == "cursor" else None)
            else:
                steps = compile_events(events, self.record_screens)
            if not steps:
                media.discard(folder)
                self._finish({"kind": "record", "status": "empty",
                              "message": "No se grabó ninguna acción. Prueba otra vez y haz algo antes de pulsar la tecla de parada."})
                return
            options = {}
            if self.record_mode == "cursor":
                options = {"cam_reset": False}
            elif self.record_monitor is not None and self.record_mode == "normal":
                # Grabada en un solo monitor: por defecto se reproduce solo en él.
                options = {"monitor": self.record_monitor, "only": True}
            routine = Routine.objects.create(
                name=self.record_name, steps=steps, screens=self.record_screens, platform=platform_key(),
                options=options,
            )
            try:
                media.adopt(folder, routine.id)
            except OSError as exc:
                log.warning("No se pudo guardar el vídeo de la rutina: %s", exc)
                media.discard(folder)
            self._finish({"kind": "record", "status": "saved", "routine_id": routine.id,
                          "message": f"«{routine.name}» guardada con {len(steps)} pasos."})
        except Exception as exc:
            log.exception("Error al guardar la grabación")
            media.discard(folder)
            self._finish({"kind": "record", "status": "error", "message": f"No se pudo guardar: {exc}"})

    # -- reproducción -----------------------------------------------------
    def play(self, routine_id: int, options: dict | None = None, countdown: int | None = None):
        from .models import AppSettings, Routine, RunLog

        self._ensure_ready()
        routine = Routine.objects.get(pk=routine_id)
        if not routine.steps:
            raise ValueError("Esta rutina no tiene pasos.")
        settings = AppSettings.load()
        opts = normalize_options({**(routine.options or {}), **(options or {})})
        steps = list(routine.steps)
        store = media.store(routine.id) if opts["cursor_recovery"] or opts["ai_clicks"] else None
        index = store.index() if store else None
        if opts["cursor_recovery"]:
            from engine.cursor_recovery import recover_game_cursor

            steps = recover_game_cursor(steps, routine.screens, index["frames"] if index else [])
        if opts["ai_clicks"]:
            if not index or not index.get("frames") or not index.get("region"):
                raise ValueError("La búsqueda de controles con IA necesita el vídeo de la grabación.")
            if not any(s["type"] in ("click", "mouse_down") and s.get("button", "left") == "left"
                       and "pos" in s and "rt" in s for s in steps):
                raise ValueError("La rutina necesita clics grabados con posición. Usa «Juegos con cursor» o recupera el cursor del vídeo.")
        seconds = settings.countdown if countdown is None else max(0, min(int(countdown), 30))
        seconds += opts["start_delay"]
        with self._lock:
            if self.state != "idle":
                raise EngineBusy("Ya hay una grabación o reproducción en marcha.")
            self.state = "countdown"
            self.mode = "play"
            self._cancel.clear()
            self.countdown_until = time.time() + seconds
            self.routine_id = routine.id
            self.routine_name = routine.name
            self.play_options = opts
            self.play_started = 0.0
            self.iteration_length = routine_duration(steps, opts["speed"])
            self.progress = {"iteration": 1, "step_index": -1, "step_total": len(routine.steps)}
        provider = None
        visual_clicks = None
        try:
            if opts["ai_return"] or opts["ai_clicks"]:
                provider = self._ai_provider(opts, settings)
            plan = self._realign_plan(routine, opts, settings, provider)
            if opts["ai_clicks"]:
                from engine.ai.clicks import VisualClicks

                visual_clicks = VisualClicks(provider, store, index, settings.ai_timeout)
            if provider is not None:
                provider.warm()
        except Exception:
            if provider is not None:
                provider.close()
            with self._lock:
                self.state, self.mode = "idle", None
            raise
        run = RunLog.objects.create(routine=routine, options=opts)
        self.run_id = run.id
        threading.Thread(
            target=_db_thread(self._play_thread),
            args=(routine.id, steps, list(routine.screens), opts, seconds,
                   self._key(settings.abort_play_key, "f10"), plan, visual_clicks),
            daemon=True,
        ).start()

    @staticmethod
    def _ai_provider(opts, settings):
        from engine.ai import make_provider

        from .secrets import secret_store

        provider = make_provider(opts["ai_provider"], claude_model=settings.claude_model,
                                 gemini_model=settings.gemini_model, gemini_app_model=settings.gemini_app_model,
                                 secrets=secret_store())
        status = provider.status()
        if not status.configured:
            raise ValueError(f"{provider.label}: {status.detail}")
        return provider

    def _realign_plan(self, routine, opts: dict, settings, provider=None) -> RealignPlan | None:
        """Prepara el retorno al inicio (o None si no hay nada que hacer).

        - «Restablecer la cámara» (por defecto en rutinas de juego): local, sin IA; si falta la
          captura de inicio o numpy, simplemente no se hace.
        - «Volver al mismo sitio con IA»: falla pronto y con un mensaje claro si no se puede."""
        has_look = any(s["type"] == "look" for s in routine.steps)
        cursor_game = opts["cursor_recovery"] or any(s.get("timed") or (
            s["type"] in ("mouse_down", "mouse_up", "wheel") and "pos" in s) for s in routine.steps)
        want_camera = bool(opts.get("cam_reset")) and has_look and not cursor_game
        if not opts.get("ai_return"):
            if not want_camera:
                return None
            return self._camera_plan(routine)
        from engine.ai.servo import allowed_keys_from_steps, look_hint_from_steps

        folder = media.routine_dir(routine.id)
        anchor = media.store(routine.id).anchor()
        if not anchor:
            raise ValueError("Esta rutina no tiene captura del punto de inicio. Vuelve a grabarla para usar el "
                             "retorno con IA.")
        try:
            meta = json.loads((folder / "anchor.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
        monitors = get_monitors()
        idx = int(meta.get("monitor", 0))
        mon = monitors[idx] if 0 <= idx < len(monitors) else next((m for m in monitors if m.get("primary")), monitors[0])
        vision, calib = self._local_vision(routine, anchor, meta) if want_camera else (None, None)
        net_look = sum(int(p.get("dx", 0)) for s in routine.steps if s.get("type") == "look"
                       for p in (s.get("path") or [])) if vision is not None else 0
        return RealignPlan(
            provider=provider, anchor=anchor, region=(mon["x"], mon["y"], mon["width"], mon["height"]),
            each=bool(opts.get("ai_each")), max_attempts=settings.ai_max_attempts, timeout=float(settings.ai_timeout),
            allowed_keys=allowed_keys_from_steps(routine.steps), look_hint=look_hint_from_steps(routine.steps),
            vision=vision, calib=calib, net_look=net_look, camera_each=want_camera and vision is not None,
        )

    def _camera_plan(self, routine) -> RealignPlan | None:
        """Solo cámara, sin IA: antes de cada vuelta la vista vuelve a quedar como al empezar."""
        anchor = media.store(routine.id).anchor()
        if not anchor:
            return None
        folder = media.routine_dir(routine.id)
        try:
            meta = json.loads((folder / "anchor.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
        vision, calib = self._local_vision(routine, anchor, meta)
        if vision is None:
            return None
        monitors = get_monitors()
        idx = int(meta.get("monitor", 0))
        mon = monitors[idx] if 0 <= idx < len(monitors) else next((m for m in monitors if m.get("primary")), monitors[0])
        net_look = sum(int(p.get("dx", 0)) for s in routine.steps if s.get("type") == "look"
                       for p in (s.get("path") or []))
        return RealignPlan(provider=None, anchor=anchor, region=(mon["x"], mon["y"], mon["width"], mon["height"]),
                           vision=vision, calib=calib, net_look=net_look, camera_each=True)

    @staticmethod
    def _local_vision(routine, anchor: bytes, meta: dict):
        """Visión local para alinear la cámara sin IA. Usa el vídeo de la grabación para saber
        qué partes de la pantalla son HUD (nunca cambian) y cuánto se parece «estar en el inicio».
        Devuelve (None, None) si no se puede (por ejemplo, sin numpy): entonces decide solo la IA."""
        try:
            from engine.ai import vision as V
        except Exception:
            return None, None
        try:
            store = media.store(routine.id)
            idx = store.index()
            frames, still = [], []
            if idx and idx.get("frames"):
                crop = None
                vr, ar = idx.get("region"), meta.get("region")
                if vr and ar and vr != ar:
                    # El vídeo abarca más que el monitor del juego: recortar a esa zona.
                    if ar[0] >= vr[0] and ar[1] >= vr[1] and ar[0] + ar[2] <= vr[0] + vr[2] \
                            and ar[1] + ar[3] <= vr[1] + vr[3]:
                        crop = ar
                    else:
                        idx = None
                if idx:
                    from io import BytesIO

                    from PIL import Image

                    n = len(idx["frames"])
                    first_rt = min((s["rt"] for s in routine.steps if isinstance(s.get("rt"), (int, float))),
                                   default=0.5)
                    picks = sorted(set(range(0, n, max(1, n // 24))))
                    for i in picks:
                        data = store.frame(i)
                        if not data:
                            continue
                        img = Image.open(BytesIO(data))
                        if crop:
                            sx, sy = img.width / vr[2], img.height / vr[3]
                            img = img.crop((round((crop[0] - vr[0]) * sx), round((crop[1] - vr[1]) * sy),
                                            round((crop[0] - vr[0] + crop[2]) * sx),
                                            round((crop[1] - vr[1] + crop[3]) * sy)))
                        g = V.to_gray(img)
                        frames.append(g)
                        if idx["frames"][i][0] <= min(first_rt, 0.6):
                            still.append(g)
            ref_shape = V.to_gray(anchor).shape
            frames = [f for f in frames if f.shape == ref_shape]
            still = [f for f in still if f.shape == ref_shape]
            vision = V.Vision(anchor, V.static_mask(frames))
            vision.threshold = V.threshold_from_frames(vision, still)
            return vision, V.Calibration.from_dict(meta.get("calib"))
        except Exception:
            log.exception("No se pudo preparar la visión local")
            return None, None

    @staticmethod
    def _save_calibration(routine_id: int, plan) -> None:
        """Guarda la calibración cuentas → píxeles para que la próxima vez no haga falta medirla."""
        calib = getattr(plan, "calib", None)
        if calib is None or (calib.kx is None and calib.ky is None):
            return
        path = media.routine_dir(routine_id) / "anchor.json"
        try:
            meta = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if meta.get("calib") != calib.as_dict():
            meta["calib"] = calib.as_dict()
            path.write_text(json.dumps(meta), encoding="utf-8")

    def _on_progress(self, data: dict):
        with self._lock:
            self.progress.update(data)
            if data.get("phase") == "step" and self.player is not None:
                idx = data.get("step_index", 0)
                steps = self.player.steps
                speed = self.play_options.get("speed", 1.0)
                self.progress["step_offset"] = round(sum(step_duration(s, speed) for s in steps[:idx]), 2)
                self.progress["step_started"] = time.time()

    def _play_thread(self, routine_id, steps, screens, opts, seconds, abort_key, plan=None, visual_clicks=None):
        from .models import Routine, RunLog

        status, error, iterations, notes = "stopped", None, 0, []
        try:
            if self._countdown(seconds):
                player = Player(steps, screens, opts, abort_key, self._on_progress, realign=plan, visual_clicks=visual_clicks)
                with self._lock:
                    if self._cancel.is_set():
                        player = None
                    else:
                        self.player = player
                        self.state = "playing"
                        self.play_started = time.time()
                if player is not None:
                    status, error = player.run()
                    iterations = player.iterations_done
                    notes = player.notes
        except Exception as exc:
            log.exception("Error en la reproducción")
            status, error = "error", str(exc)
        finally:
            try:
                provider = visual_clicks.provider if visual_clicks is not None else getattr(plan, "provider", None)
                if provider is not None:
                    provider.close()
                if plan is not None:
                    self._save_calibration(routine_id, plan)
            except Exception:
                log.exception("Al cerrar la asistencia visual")
            now = timezone.now()
            RunLog.objects.filter(pk=self.run_id).update(
                status=status, error=error or ("\n".join(notes)), iterations=iterations, finished_at=now)
            if iterations:
                routine = Routine.objects.filter(pk=routine_id).first()
                if routine:
                    Routine.objects.filter(pk=routine_id).update(
                        play_count=routine.play_count + 1, last_played_at=now)
            messages = {
                "completed": "Rutina completada.",
                "stopped": "Reproducción detenida.",
                "error": f"La reproducción falló: {error}",
            }
            message = messages.get(status, status)
            if notes and status != "error":
                message += " " + " ".join(notes)
            self._finish({"kind": "play", "status": status, "routine_id": routine_id,
                          "iterations": iterations, "message": message})

    def stop_playback(self):
        with self._lock:
            if self.mode != "play":
                return
            self._cancel.set()
            if self.player is not None:
                self.player.abort()


runtime = Runtime()
