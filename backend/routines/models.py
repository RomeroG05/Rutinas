from django.db import models

from engine.compiler import routine_duration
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
        data = self.summary()
        data["steps"] = self.steps or []
        data["screens"] = self.screens or []
        return data


def _timeline(steps: list[dict]) -> list[list]:
    """Versión mínima de la línea de tiempo para la tarjeta: [carril, inicio, duración]."""
    from engine.compiler import step_duration

    lanes = {"move": 0, "click": 0, "drag": 0, "scroll": 0, "text": 1, "key": 1, "hotkey": 1,
             "wait": 2, "open_url": 2, "launch": 2}
    out, t = [], 0.0
    for s in steps[:400]:
        full = step_duration(s)
        delay = float(s.get("delay", 0))
        start = t + delay
        out.append([lanes.get(s.get("type"), 2), round(start, 2), round(max(full - delay, 0.05), 2)])
        t += full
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


HOTKEY_CHOICES = ["f6", "f7", "f8", "f9", "f10", "f11", "f12", "pause", "scroll_lock"]


class AppSettings(models.Model):
    stop_record_key = models.CharField(max_length=20, default="f9")
    abort_play_key = models.CharField(max_length=20, default="f10")
    countdown = models.PositiveSmallIntegerField(default=3)
    sounds = models.BooleanField(default=True)

    @classmethod
    def load(cls) -> "AppSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def as_dict(self) -> dict:
        return {
            "stop_record_key": self.stop_record_key,
            "abort_play_key": self.abort_play_key,
            "countdown": self.countdown,
            "sounds": self.sounds,
            "hotkey_choices": HOTKEY_CHOICES,
        }
