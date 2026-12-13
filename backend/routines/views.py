from __future__ import annotations

import json
import os
import sys
import threading
from functools import wraps
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.http import require_http_methods

from engine.platform_utils import platform_key, system_info
from engine.screens import get_monitors
from rutinas_project.version import __version__

from engine.hotkeys import HotkeyError, parse_hotkey

from . import media
from .models import AppSettings, Routine, RunLog
from .runtime import EngineBusy, EngineUnavailable, runtime
from .secrets import secret_store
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
        quality = data.get("video_quality", obj.video_quality)
        if quality not in ("off", "low", "medium", "high"):
            raise ValidationError("Calidad de vídeo no válida.")
        obj.video_quality = quality
        provider = data.get("ai_provider", obj.ai_provider)
        from engine.ai import PROVIDERS

        if provider not in PROVIDERS:
            raise ValidationError("Motor de IA no válido.")
        obj.ai_provider = provider
        for field in ("claude_model", "gemini_model", "gemini_app_model"):
            value = str(data.get(field, getattr(obj, field)) or "").strip()[:60]
            if value and not all(c.isalnum() or c in "-._:@/" for c in value):
                raise ValidationError("El nombre del modelo solo puede tener letras, números y - . _")
            setattr(obj, field, value)
        if not obj.gemini_model:
            obj.gemini_model = "gemini-2.5-flash"
        try:
            obj.ai_max_attempts = max(1, min(int(data.get("ai_max_attempts", obj.ai_max_attempts)), 30))
            obj.ai_timeout = max(20, min(int(data.get("ai_timeout", obj.ai_timeout)), 900))
        except (TypeError, ValueError):
            raise ValidationError("Los intentos y el tiempo de la IA deben ser números.")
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
        rid = r.id
        r.delete()
        media.delete_routine_media(rid)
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
    media.copy_media(r.id, copy.id)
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


# -- vídeo de la grabación -------------------------------------------------------

@api
@require_http_methods(["GET", "DELETE"])
def routine_media(request, pk: int):
    """GET: índice del vídeo (tiempos, cursor y teclas por fotograma). DELETE: borra el vídeo."""
    r = Routine.objects.get(pk=pk)
    if request.method == "DELETE":
        media.delete_routine_media(r.id, keep_anchor=True)
        return JsonResponse({"ok": True, "media": media.info(r.id)})
    idx = media.store(r.id).index()
    if not idx:
        return JsonResponse({"error": "Esta rutina no tiene vídeo."}, status=404)
    frames = idx["frames"]
    return JsonResponse({
        "region": idx["region"], "width": idx["width"], "height": idx["height"], "fps": idx["fps"],
        "bytes": idx.get("bytes", 0), "truncated": idx.get("truncated", False),
        # Solo lo que necesita el reproductor: tiempo, cursor, teclas y botones.
        "t": [f[0] for f in frames], "x": [f[3] for f in frames], "y": [f[4] for f in frames],
        "keys": [f[5] for f in frames], "buttons": [f[6] for f in frames],
    })


def _jpeg(data: bytes | None, immutable: bool = True) -> HttpResponse:
    if data is None:
        return JsonResponse({"error": "No existe."}, status=404)
    resp = HttpResponse(data, content_type="image/jpeg")
    # Cada fotograma no cambia nunca: el navegador puede guardarlo y el vídeo va fluido.
    resp["Cache-Control"] = "private, max-age=31536000, immutable" if immutable else "no-store"
    return resp


def _same_origin(request) -> bool:
    """Las capturas son privadas: ninguna otra web puede incrustarlas con <img>."""
    return request.headers.get("Sec-Fetch-Site", "same-origin") in ("same-origin", "none")


@require_http_methods(["GET"])
def routine_frame(request, pk: int, n: int):
    if not _same_origin(request):
        return JsonResponse({"error": "Prohibido."}, status=403)
    return _jpeg(media.store(pk).frame(n))


@require_http_methods(["GET"])
def routine_anchor(request, pk: int):
    if not _same_origin(request):
        return JsonResponse({"error": "Prohibido."}, status=403)
    return _jpeg(media.store(pk).anchor(), immutable=False)


@api
@require_http_methods(["GET", "DELETE"])
def media_usage(request):
    """GET: espacio que ocupan los vídeos. DELETE: borra todos los vídeos (no las rutinas)."""
    if request.method == "DELETE":
        if runtime.state != "idle":
            raise EngineBusy("Espera a que termine la grabación o reproducción.")
        for r in Routine.objects.only("id"):
            media.delete_routine_media(r.id, keep_anchor=True)
    return JsonResponse(media.usage())


# -- IA: retorno automático al punto de inicio ----------------------------------

KEY_NAMES = {"gemini": "gemini_api_key", "anthropic": "anthropic_api_key"}


def _providers():
    from engine.ai import PROVIDERS, make_provider

    s = AppSettings.load()
    return [make_provider(pid, claude_model=s.claude_model, gemini_model=s.gemini_model,
                          gemini_app_model=s.gemini_app_model, secrets=secret_store())
            for pid in PROVIDERS]


@api
@require_http_methods(["GET"])
def ai_status(request):
    """Estado de vinculación de cada motor. Comprueba en paralelo (la CLI tarda ~1 s)."""
    from concurrent.futures import ThreadPoolExecutor

    providers = _providers()
    with ThreadPoolExecutor(max_workers=len(providers)) as pool:
        statuses = list(pool.map(lambda p: p.status().as_dict(), providers))
    store = secret_store()
    return JsonResponse({
        "providers": statuses,
        "keys": {name: store.describe(key) for name, key in KEY_NAMES.items()},
        "default": AppSettings.load().ai_provider,
    })


@api
@require_http_methods(["PUT", "DELETE"])
def ai_key(request, name: str):
    """Guarda o borra una clave de API. La clave nunca se devuelve."""
    key = KEY_NAMES.get(name)
    if not key:
        raise ValidationError("Clave desconocida.")
    store = secret_store()
    if request.method == "DELETE":
        store.delete(key)
        return JsonResponse(store.describe(key))
    value = str(_body(request).get("value", "")).strip()
    if len(value) < 20 or len(value) > 400 or any(c.isspace() for c in value):
        raise ValidationError("Esa clave no parece válida: pégala completa, sin espacios.")
    store.set(key, value)
    return JsonResponse(store.describe(key))


@api
@require_http_methods(["POST"])
def ai_test(request):
    """Prueba real del motor elegido (puede gastar una llamada mínima)."""
    from engine.ai import ProviderError

    pid = _body(request).get("provider")
    provider = next((p for p in _providers() if p.id == pid), None)
    if provider is None:
        raise ValidationError("Motor de IA no válido.")
    try:
        return JsonResponse({"ok": True, "message": provider.test()})
    except ProviderError as exc:
        return JsonResponse({"ok": False, "message": str(exc)})


@api
@require_http_methods(["POST"])
def ai_connect(request):
    from engine.ai import PROVIDERS
    """«Conectar»: abre el inicio de sesión de la aplicación (Claude Code o Antigravity)
    en una ventana visible. La sesión la gestiona la aplicación; Rutinas no la ve."""
    from engine.ai.connect import connect

    pid = _body(request).get("provider")
    if pid not in PROVIDERS:
        raise ValidationError("Motor de IA no válido.")
    return JsonResponse(connect(pid))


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
    mode = data.get("mode")
    if mode not in ("game", "cursor"):
        mode = "normal"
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


# -- actualizaciones ---------------------------------------------------------------

def _update_kind() -> str:
    from engine import updater

    return updater.install_kind(settings.FROZEN, settings.PROJECT_ROOT)


@api
@require_http_methods(["GET"])
def update_check(request):
    """¿Hay una versión nueva en GitHub? (no instala nada)."""
    from engine import updater

    kind = _update_kind()
    try:
        if kind == "git":
            info = updater.check_git(settings.PROJECT_ROOT, __version__)
        elif kind == "source":
            info = {"kind": kind, "current": __version__, "available": False, "can_apply": False,
                    "reason": "Esta copia del código no viene de git: descarga la nueva desde GitHub."}
        else:
            info = updater.check_release(kind, __version__)
    except updater.UpdateError as exc:
        return JsonResponse({"kind": kind, "current": __version__, "error": str(exc)})
    return JsonResponse(info)


@api
@require_http_methods(["POST"])
def update_apply(request):
    """Instala la actualización y reinicia Rutinas. Solo desde la propia aplicación."""
    from engine import updater

    if not _same_origin(request):
        return JsonResponse({"error": "Prohibido."}, status=403)
    if runtime.state != "idle":
        raise EngineBusy("Espera a que termine la grabación o reproducción.")
    kind = _update_kind()
    try:
        if kind == "git":
            info = updater.check_git(settings.PROJECT_ROOT, __version__)
            if not info["can_apply"]:
                raise ValidationError(info["reason"] or "Ya tienes la última versión.")
            message = updater.apply_git(settings.PROJECT_ROOT)
            relaunch = updater.relaunch_source(settings.PROJECT_ROOT, int(request.get_port()))
        elif kind in ("windows", "deb"):
            info = updater.check_release(kind, __version__)
            if not info["can_apply"]:
                raise ValidationError(info["reason"] or "Ya tienes la última versión.")
            file = updater.download(info["asset"], updater.temp_dir())
            if kind == "windows":
                relaunch = updater.relaunch_windows_installer(file, Path(sys.executable))
            else:
                relaunch = updater.relaunch_deb(file)
            message = f"Instalando Rutinas {info['latest']}…"
        else:
            raise ValidationError("Esta copia no se puede actualizar sola: descarga la nueva versión desde GitHub.")
    except updater.UpdateError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=502)
    updater.spawn(relaunch)
    runtime.stop_playback()
    runtime.cancel_recording()
    threading.Timer(0.8, lambda: os._exit(0)).start()
    return JsonResponse({"ok": True, "message": message, "restarting": True})


@api
@require_http_methods(["POST"])
def shutdown(request):
    """Cierra Rutinas por completo (detiene antes cualquier grabación o reproducción)."""
    runtime.stop_playback()
    runtime.cancel_recording()
    threading.Timer(0.8, lambda: os._exit(0)).start()
    return JsonResponse({"ok": True})
