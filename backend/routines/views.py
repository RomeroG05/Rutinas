from __future__ import annotations

import json
import os
import threading
from functools import wraps

from django.conf import settings
from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.http import require_http_methods

from engine.platform_utils import platform_key, system_info
from engine.screens import get_monitors
from rutinas_project.version import __version__

from engine.hotkeys import HotkeyError, parse_hotkey

from .models import AppSettings, Routine, RunLog
from .runtime import EngineBusy, EngineUnavailable, runtime
from .validation import ValidationError, clean_options, clean_steps


def _body(request) -> dict:
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ValidationError("El contenido enviado no es JSON válido.")
    if not isinstance(data, dict):
        raise ValidationError("Se esperaba un objeto JSON.")
    return data


def api(fn):
    @wraps(fn)
    def wrapper(request, *args, **kwargs):
        try:
            return fn(request, *args, **kwargs)
        except Routine.DoesNotExist:
            return JsonResponse({"error": "Esa rutina ya no existe."}, status=404)
        except ValidationError as exc:
            return JsonResponse({"error": str(exc)}, status=400)
        except EngineBusy as exc:
            return JsonResponse({"error": str(exc)}, status=409)
        except EngineUnavailable as exc:
            return JsonResponse({"error": str(exc)}, status=503)
        except ValueError as exc:
            return JsonResponse({"error": str(exc)}, status=400)
    return wrapper


def spa_index(request, *args, **kwargs):
    index = settings.FRONTEND_DIST / "index.html"
    if index.exists():
        return FileResponse(open(index, "rb"), content_type="text/html; charset=utf-8")
    return HttpResponse(
        "<h1>Rutinas</h1><p>La interfaz no está compilada. Ejecuta <code>npm run build</code> en la carpeta frontend.</p>",
        status=503,
    )


# -- sistema -------------------------------------------------------------------

@api
@require_http_methods(["GET"])
def system(request):
    info = system_info()
    info["monitors"] = get_monitors()
    info["settings"] = AppSettings.load().as_dict()
    info["version"] = __version__
    info["installed"] = bool(getattr(settings, "FROZEN", False))
    return JsonResponse(info)


@api
@require_http_methods(["GET"])
def status(request):
    return JsonResponse(runtime.status())


@api
@require_http_methods(["GET", "PUT"])
def app_settings(request):
    obj = AppSettings.load()
    if request.method == "PUT":
        data = _body(request)

        def hotkey(field, label, allow_empty=False):
            raw = data.get(field, getattr(obj, field))
            if allow_empty and not raw:
                return None, ""
            try:
                hk = parse_hotkey(raw)
            except HotkeyError as exc:
                raise ValidationError(f"{label}: {exc}")
            return hk, hk.spec

        start_hk, start = hotkey("start_record_key", "Empezar a grabar", allow_empty=True)
        stop_hk, stop = hotkey("stop_record_key", "Terminar la grabación")
        abort_hk, abort = hotkey("abort_play_key", "Detener la reproducción")
        if abort_hk in (start_hk, stop_hk):
            raise ValidationError("La tecla para detener la reproducción debe ser distinta de las de grabar.")
        try:
            countdown = int(data.get("countdown", obj.countdown))
        except (TypeError, ValueError):
            raise ValidationError("La cuenta atrás debe ser un número.")
        obj.start_record_key = start
        obj.stop_record_key = stop
        obj.abort_play_key = abort
        obj.countdown = max(0, min(countdown, 30))
        obj.sounds = bool(data.get("sounds", obj.sounds))
        obj.save()
        runtime.reload_hotkeys()
    return JsonResponse(obj.as_dict())


# -- rutinas -------------------------------------------------------------------

@api
@require_http_methods(["GET", "POST"])
def routines(request):
    if request.method == "GET":
        return JsonResponse({"routines": [r.summary() for r in Routine.objects.all()]})
    data = _body(request)
    name = str(data.get("name", "")).strip()[:120]
    if not name:
        raise ValidationError("Ponle un nombre a la rutina.")
    r = Routine.objects.create(
        name=name,
        description=str(data.get("description", ""))[:2000],
        steps=clean_steps(data.get("steps", [])),
        screens=data.get("screens") if isinstance(data.get("screens"), list) else get_monitors(),
        platform=str(data.get("platform") or platform_key())[:20],
        options=clean_options(data.get("options")),
    )
    return JsonResponse(r.detail(), status=201)


@api
@require_http_methods(["GET", "PUT", "PATCH", "DELETE"])
def routine_detail(request, pk: int):
    r = Routine.objects.get(pk=pk)
    if request.method == "GET":
        return JsonResponse(r.detail())
    if request.method == "DELETE":
        if runtime.mode == "play" and runtime.routine_id == r.id:
            raise EngineBusy("No se puede borrar mientras se reproduce.")
        r.delete()
        return JsonResponse({"ok": True})
    data = _body(request)
    if "name" in data:
        name = str(data["name"]).strip()[:120]
        if not name:
            raise ValidationError("El nombre no puede quedar vacío.")
        r.name = name
    if "description" in data:
        r.description = str(data["description"])[:2000]
    if "steps" in data:
        r.steps = clean_steps(data["steps"])
    if "options" in data:
        r.options = clean_options(data["options"])
    r.save()
    return JsonResponse(r.detail())


@api
@require_http_methods(["POST"])
def routine_duplicate(request, pk: int):
    r = Routine.objects.get(pk=pk)
    copy = Routine.objects.create(
        name=f"{r.name} (copia)"[:120], description=r.description, steps=r.steps,
        screens=r.screens, platform=r.platform, options=r.options,
    )
    return JsonResponse(copy.detail(), status=201)


@api
@require_http_methods(["GET"])
def routine_export(request, pk: int):
    r = Routine.objects.get(pk=pk)
    payload = {
        "format": "rutinas/1",
        "name": r.name, "description": r.description, "steps": r.steps,
        "screens": r.screens, "platform": r.platform, "options": r.options,
    }
    resp = JsonResponse(payload, json_dumps_params={"ensure_ascii": False, "indent": 2})
    safe = "".join(c if c.isalnum() or c in "-_ " else "_" for c in r.name).strip() or "rutina"
    resp["Content-Disposition"] = f'attachment; filename="{safe}.rutina.json"'
    return resp


@api
@require_http_methods(["POST"])
def routine_import(request):
    data = _body(request)
    if data.get("format") != "rutinas/1":
        raise ValidationError("Este archivo no es una rutina exportada desde Rutinas.")
    name = str(data.get("name") or "Rutina importada").strip()[:120]
    screens = data.get("screens") if isinstance(data.get("screens"), list) else []
    r = Routine.objects.create(
        name=name, description=str(data.get("description", ""))[:2000],
        steps=clean_steps(data.get("steps", [])), screens=screens or get_monitors(),
        platform=str(data.get("platform", ""))[:20], options=clean_options(data.get("options")),
    )
    return JsonResponse(r.detail(), status=201)


@api
@require_http_methods(["GET"])
def runs(request):
    qs = RunLog.objects.select_related("routine")
    routine_id = request.GET.get("routine")
    if routine_id:
        qs = qs.filter(routine_id=routine_id)
    return JsonResponse({"runs": [x.as_dict() for x in qs[:100]]})


# -- motor -----------------------------------------------------------------------

@api
@require_http_methods(["POST"])
def record_start(request):
    data = _body(request)
    monitor = data.get("monitor")
    try:
        monitor = None if monitor in (None, "", "all") else int(monitor)
    except (TypeError, ValueError):
        raise ValidationError("Monitor no válido.")
    mode = "game" if data.get("mode") == "game" else "normal"
    runtime.start_recording(str(data.get("name", "")), data.get("countdown"), monitor, mode)
    s = AppSettings.load()
    if (s.record_monitor, s.record_mode) != (monitor, mode):  # el atajo usará la misma elección
        s.record_monitor, s.record_mode = monitor, mode
        s.save(update_fields=["record_monitor", "record_mode"])
    return JsonResponse(runtime.status())


@api
@require_http_methods(["POST"])
def record_stop(request):
    runtime.stop_recording(via="ui")
    return JsonResponse(runtime.status())


@api
@require_http_methods(["POST"])
def record_cancel(request):
    runtime.cancel_recording()
    return JsonResponse(runtime.status())


@api
@require_http_methods(["POST"])
def play(request, pk: int):
    data = _body(request)
    options = clean_options(data.get("options")) if data.get("options") else None
    if data.get("save_options") and options:
        r = Routine.objects.get(pk=pk)
        r.options = options
        r.save(update_fields=["options", "updated_at"])
    runtime.play(pk, options, data.get("countdown"))
    return JsonResponse(runtime.status())


@api
@require_http_methods(["POST"])
def play_stop(request):
    runtime.stop_playback()
    return JsonResponse(runtime.status())


@api
@require_http_methods(["POST"])
def hotkeys_pause(request):
    """Pausa (seconds > 0) o reanuda (0) el atajo global para empezar a grabar."""
    try:
        seconds = float(_body(request).get("seconds", 0))
    except (TypeError, ValueError):
        raise ValidationError("Tiempo no válido.")
    runtime.pause_hotkeys(seconds)
    return JsonResponse({"ok": True})


@api
@require_http_methods(["POST"])
def shutdown(request):
    """Cierra Rutinas por completo (detiene antes cualquier grabación o reproducción)."""
    runtime.stop_playback()
    runtime.cancel_recording()
    threading.Timer(0.8, lambda: os._exit(0)).start()
    return JsonResponse({"ok": True})
