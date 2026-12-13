from django.db import models

from engine.compiler import routine_duration
from engine.hotkeys import hotkey_label
from engine.player import DEFAULT_OPTIONS


def default_options():
    return dict(DEFAULT_OPTIONS)


class Routine(models.Model):
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    steps = models.JSONField(default=list)
    screens = models.JSONField(default=list)  # monitores al grabar
    platform = models.CharField(max_length=20, blank=True, default="")
    options = models.JSONField(default=default_options)
    play_count = models.PositiveIntegerField(default=0)
    last_played_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.name

    def summary(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "step_count": len(self.steps or []),
            "duration": routine_duration(self.steps or []),
            "screen_count": len(self.screens or []),
            "platform": self.platform,
            "options": {**default_options(), **(self.options or {})},
            "play_count": self.play_count,
            "last_played_at": self.last_played_at.isoformat() if self.last_played_at else None,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "timeline": _timeline(self.steps or []),
        }

    def detail(self) -> dict:
        from . import media

        data = self.summary()
        data["steps"] = self.steps or []
        data["screens"] = self.screens or []
        data["media"] = media.info(self.id)
        return data


def _timeline(steps: list[dict]) -> list[list]:
    """Versión mínima de la línea de tiempo para la tarjeta: [carril, inicio, duración]."""
    from engine.compiler import step_duration
    from engine.keys import key_id

    lanes = {"move": 0, "click": 0, "drag": 0, "scroll": 0, "look": 0, "wheel": 0,
             "mouse_down": 0, "mouse_up": 0, "text": 1, "key": 1, "hotkey": 1,
             "key_down": 1, "key_up": 1, "wait": 2, "open_url": 2, "launch": 2}
    out, t = [], 0.0
    held: dict[str, list] = {}  # tecla o botón mantenido -> su barra
    for s in steps[:400]:
        full = step_duration(s)
        delay = float(s.get("delay", 0))
        start = t + delay
        t += full
        kind = s.get("type")
        hold_id = key_id(s.get("key")) if kind in ("key_down", "key_up") else f"b:{s.get('button')}"
        if kind in ("key_up", "mouse_up") and hold_id in held:
            bar = held.pop(hold_id)
            bar[2] = round(max(start - bar[1], 0.05), 2)  # la barra dura lo que estuvo pulsada
            continue
        bar = [lanes.get(kind, 2), round(start, 2), round(max(full - delay, 0.05), 2)]
        if kind in ("key_down", "mouse_down"):
            held[hold_id] = bar
        out.append(bar)
    return out


class RunLog(models.Model):
    STATUS = [("running", "En curso"), ("completed", "Completada"), ("stopped", "Detenida"), ("error", "Error")]

    routine = models.ForeignKey(Routine, on_delete=models.CASCADE, related_name="runs")
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default="running")
    iterations = models.PositiveIntegerField(default=0)
    options = models.JSONField(default=dict)
    error = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-started_at"]

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "routine_id": self.routine_id,
            "routine_name": self.routine.name if self.routine_id else "",
            "started_at": self.started_at.isoformat(),
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "status": self.status,
            "iterations": self.iterations,
            "options": self.options,
            "error": self.error,
        }




class AppSettings(models.Model):
    start_record_key = models.CharField(max_length=40, default="f8", blank=True)  # "" = sin atajo
    stop_record_key = models.CharField(max_length=40, default="f9")
    abort_play_key = models.CharField(max_length=40, default="f10")
    record_monitor = models.PositiveSmallIntegerField(null=True, blank=True)  # None = todas
    record_mode = models.CharField(max_length=10, default="normal")  # normal | game | cursor
    countdown = models.PositiveSmallIntegerField(default=3)
    sounds = models.BooleanField(default=True)
    # Vídeo de la grabación para la vista previa: off | low | medium | high
    video_quality = models.CharField(max_length=10, default="medium")
    # Retorno automático con IA
    ai_provider = models.CharField(max_length=10, default="claude")  # motor por defecto: claude | gemini | codex
    claude_model = models.CharField(max_length=60, blank=True, default="")  # "" = el de Claude Code
    gemini_model = models.CharField(max_length=60, default="gemini-2.5-flash")  # con clave de API
    gemini_app_model = models.CharField(max_length=60, blank=True, default="")  # en Antigravity; "" = el más rápido
    ai_max_attempts = models.PositiveSmallIntegerField(default=8)
    ai_timeout = models.PositiveSmallIntegerField(default=120)  # s en total

    @classmethod
    def load(cls) -> "AppSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def as_dict(self) -> dict:
        return {
            "start_record_key": self.start_record_key,
            "stop_record_key": self.stop_record_key,
            "abort_play_key": self.abort_play_key,
            "countdown": self.countdown,
            "sounds": self.sounds,
            "record_monitor": self.record_monitor,
            "record_mode": self.record_mode,
            "video_quality": self.video_quality,
            "ai_provider": self.ai_provider,
            "claude_model": self.claude_model,
            "gemini_model": self.gemini_model,
            "gemini_app_model": self.gemini_app_model,
            "ai_max_attempts": self.ai_max_attempts,
            "ai_timeout": self.ai_timeout,
            "labels": {
                "start_record_key": hotkey_label(self.start_record_key) if self.start_record_key else "",
                "stop_record_key": hotkey_label(self.stop_record_key),
                "abort_play_key": hotkey_label(self.abort_play_key),
            },
        }
