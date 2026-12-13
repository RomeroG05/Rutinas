"""Validación de pasos y opciones que llegan desde la interfaz o de archivos importados."""
from __future__ import annotations

from engine.compiler import new_id, text_from_chars
from engine.gameinput import MOUSE_BUTTONS
from engine.player import normalize_options

MAX_STEPS = 20000


class ValidationError(ValueError):
    pass


def _num(v, lo, hi, default=0.0) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if f != f:  # NaN
        return default
    return min(max(f, lo), hi)


def _int(v, lo, hi, default=0) -> int:
    return int(_num(v, lo, hi, default))


def _pos(p) -> dict:
    if not isinstance(p, dict):
        raise ValidationError("Posición de ratón no válida.")
    return {
        "x": _int(p.get("x"), -100000, 100000), "y": _int(p.get("y"), -100000, 100000),
        "m": _int(p.get("m"), 0, 32), "rx": round(_num(p.get("rx"), 0, 1, 0.5), 5),
        "ry": round(_num(p.get("ry"), 0, 1, 0.5), 5),
    }


def _key(k) -> dict:
    if not isinstance(k, dict):
        raise ValidationError("Tecla no válida.")
    out = {}
    if isinstance(k.get("name"), str) and k["name"].replace("_", "").isalnum():
        out["name"] = k["name"][:30]
    if isinstance(k.get("char"), str) and len(k["char"]) == 1:
        out["char"] = k["char"]
    if k.get("vk") is not None:
        out["vk"] = _int(k["vk"], 0, 0xFFFFFF)
    if k.get("dead"):
        out["dead"] = True
    if not ({"name", "char", "vk"} & out.keys()):
        raise ValidationError("Tecla vacía.")
    return out


def _path(path, precision=3) -> list[dict]:
    if not isinstance(path, list) or not path:
        raise ValidationError("Recorrido de ratón vacío.")
    return [{"p": _pos(pt.get("p")), "dt": round(_num(pt.get("dt"), 0, 600), precision)}
            for pt in path[:20000] if isinstance(pt, dict)]


def clean_step(s) -> dict:
    if not isinstance(s, dict):
        raise ValidationError("Paso no válido.")
    t = s.get("type")
    timed = t == "move" and s.get("timed") is True
    exact = timed or t in ("key_down", "key_up", "mouse_down", "mouse_up", "wheel", "look")
    out = {"id": str(s.get("id") or new_id())[:20], "type": t,
           "delay": round(_num(s.get("delay"), 0, 3600), 4 if exact else 3)}
    if s.get("note"):
        out["note"] = str(s["note"])[:200]
    if s.get("rt") is not None:  # momento de la grabación (vídeo)
        out["rt"] = round(_num(s.get("rt"), 0, 86400), 4)
    if t in ("move", "drag"):
        out["path"] = _path(s.get("path"), 4 if timed else 3)
        if timed:
            out["timed"] = True
        if t == "drag":
            out["button"] = s.get("button") if s.get("button") in MOUSE_BUTTONS else "left"
    elif t == "click":
        out["pos"] = _pos(s.get("pos"))
        out["button"] = s.get("button") if s.get("button") in MOUSE_BUTTONS else "left"
        out["count"] = _int(s.get("count"), 1, 3, 1)
        out["hold"] = round(_num(s.get("hold"), 0, 10, 0.05), 3)
    elif t == "scroll":
        out["pos"] = _pos(s.get("pos"))
        out["dx"] = _int(s.get("dx"), -500, 500)
        out["dy"] = _int(s.get("dy"), -500, 500)
    elif t == "text":
        chars = s.get("chars")
        if isinstance(chars, list) and chars:
            out["chars"] = [{"k": _key(c.get("k")),
                             "mods": [m for m in (c.get("mods") or []) if m in ("shift", "altgr")],
                             "dt": round(_num(c.get("dt"), 0, 60), 3)}
                            for c in chars[:20000] if isinstance(c, dict)]
            out["text"] = text_from_chars(out["chars"])
            # Si el texto se editó a mano, se escribe el texto nuevo, no las teclas grabadas.
            if isinstance(s.get("text"), str) and s["text"] != out["text"]:
                out.pop("chars")
                out["text"] = s["text"][:20000]
        else:
            out["text"] = str(s.get("text", ""))[:20000]
            out["chars"] = None
    elif t == "key":
        out["key"] = _key(s.get("key"))
        out["times"] = _int(s.get("times"), 1, 500, 1)
    elif t == "hotkey":
        keys = s.get("keys")
        if not isinstance(keys, list) or not keys:
            raise ValidationError("El atajo no tiene teclas.")
        out["keys"] = [_key(k) for k in keys[:6]]
        out["times"] = _int(s.get("times"), 1, 500, 1)
    elif t in ("key_down", "key_up"):
        out["key"] = _key(s.get("key"))
    elif t in ("mouse_down", "mouse_up"):
        out["button"] = s.get("button") if s.get("button") in MOUSE_BUTTONS else "left"
    elif t == "wheel":
        out["dx"] = _int(s.get("dx"), -500, 500)
        out["dy"] = _int(s.get("dy"), -500, 500)
    elif t == "look":
        path = s.get("path")
        if not isinstance(path, list) or not path:
            raise ValidationError("Movimiento de cámara vacío.")
        out["path"] = [{"dx": _int(p.get("dx"), -100000, 100000), "dy": _int(p.get("dy"), -100000, 100000),
                        "dt": round(_num(p.get("dt"), 0, 600), 4)}
                       for p in path[:200000] if isinstance(p, dict)]
    elif t == "wait":
        out["seconds"] = round(_num(s.get("seconds"), 0, 86400, 1), 3)
    elif t == "open_url":
        url = str(s.get("url", "")).strip()[:2000]
        if not url:
            raise ValidationError("Escribe la dirección web que quieres abrir.")
        out["url"] = url
    elif t == "launch":
        cmd = str(s.get("command", "")).strip()[:2000]
        if not cmd:
            raise ValidationError("Escribe el programa que quieres abrir.")
        out["command"] = cmd
    else:
        raise ValidationError(f"Tipo de paso desconocido: {t!r}")
    if t in ("mouse_down", "mouse_up", "wheel") and s.get("pos") is not None:
        out["pos"] = _pos(s["pos"])
    return out


def clean_steps(steps) -> list[dict]:
    if not isinstance(steps, list):
        raise ValidationError("Los pasos deben ser una lista.")
    if len(steps) > MAX_STEPS:
        raise ValidationError(f"Una rutina admite como máximo {MAX_STEPS} pasos.")
    return [clean_step(s) for s in steps]


def clean_options(options) -> dict:
    if options is None:
        return normalize_options({})
    if not isinstance(options, dict):
        raise ValidationError("Opciones no válidas.")
    return normalize_options(options)
