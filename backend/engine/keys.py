"""Conversión entre teclas de pynput y diccionarios JSON portables.

Una tecla se guarda como:
    {"name": "enter"}                 tecla especial (pynput.keyboard.Key)
    {"char": "a", "vk": 65}           carácter (vk opcional, específico del SO)
    {"char": "´", "dead": true}       tecla muerta (acentos)
    {"vk": 179}                       tecla sin carácter (multimedia, etc.)
"""
from __future__ import annotations

import unicodedata

from .platform_utils import IS_WINDOWS

MODIFIER_GROUPS = {
    "ctrl": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl",
    "alt": "alt", "alt_l": "alt", "alt_r": "alt",
    "alt_gr": "altgr",
    "shift": "shift", "shift_l": "shift", "shift_r": "shift",
    "cmd": "cmd", "cmd_l": "cmd", "cmd_r": "cmd",
}
MOD_ORDER = ["ctrl", "alt", "altgr", "shift", "cmd"]

# Acentos de teclas muertas -> carácter combinante
DEAD_TO_COMBINING = {
    "´": "́", "'": "́", "́": "́",
    "`": "̀", "̀": "̀",
    "^": "̂", "̂": "̂",
    "¨": "̈", "̈": "̈",
    "~": "̃", "̃": "̃",
}

KEY_LABELS = {
    "enter": "Enter", "tab": "Tab", "space": "Espacio", "backspace": "Borrar",
    "delete": "Supr", "esc": "Esc", "up": "↑", "down": "↓", "left": "←", "right": "→",
    "home": "Inicio", "end": "Fin", "page_up": "RePág", "page_down": "AvPág",
    "insert": "Insert", "caps_lock": "Bloq Mayús", "print_screen": "Impr Pant",
    "ctrl": "Ctrl", "alt": "Alt", "altgr": "AltGr", "alt_gr": "AltGr", "shift": "Mayús",
    "cmd": "Windows" if IS_WINDOWS else "Super", "menu": "Menú",
    "media_play_pause": "Play/Pausa", "media_next": "Siguiente pista",
    "media_previous": "Pista anterior", "media_volume_up": "Subir volumen",
    "media_volume_down": "Bajar volumen", "media_volume_mute": "Silenciar",
}


def is_modifier(kd: dict | None) -> bool:
    return bool(kd) and kd.get("name") in MODIFIER_GROUPS


def modifier_group(kd: dict) -> str | None:
    return MODIFIER_GROUPS.get(kd.get("name", "")) if kd else None


def key_to_dict(key) -> dict | None:
    from pynput.keyboard import Key

    if isinstance(key, Key):
        return {"name": key.name}
    vk = getattr(key, "vk", None)
    ch = getattr(key, "char", None)
    dead = bool(getattr(key, "is_dead", False))
    if ch is not None and len(ch) == 1:
        if dead or (unicodedata.category(ch) == "Mn"):
            return {"char": ch, "dead": True, "vk": vk}
        if ch.isprintable():
            return {"char": ch, "vk": vk}
    if vk is not None:
        # En Windows, con Ctrl pulsado, pynput entrega caracteres de control
        # (Ctrl+C -> '\x03'); recuperamos la letra a partir del código virtual.
        if IS_WINDOWS and (0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39):
            return {"char": chr(vk).lower(), "vk": vk}
        return {"vk": vk}
    return None


def key_id(kd: dict | None) -> str:
    """Identidad estable de una tecla física (igual al pulsarla y al soltarla)."""
    if not kd:
        return ""
    if kd.get("name"):
        return "n:" + kd["name"]
    if kd.get("char"):
        return "c:" + kd["char"].lower()
    return f"v:{kd.get('vk')}"


def same_key(a: dict | None, b: dict | None) -> bool:
    if not a or not b:
        return False
    if "name" in a or "name" in b:
        return a.get("name") == b.get("name")
    if a.get("vk") is not None and b.get("vk") is not None:
        return a["vk"] == b["vk"]
    return a.get("char") == b.get("char")


def dict_to_key(kd: dict):
    from pynput.keyboard import Key, KeyCode

    if not kd:
        return None
    name = kd.get("name")
    if name:
        if name == "altgr":
            name = "alt_gr"
        return getattr(Key, name, None)
    ch = kd.get("char")
    vk = kd.get("vk")
    if IS_WINDOWS:
        if vk is not None:
            return KeyCode.from_vk(int(vk))
        if ch and len(ch) == 1 and ch.isascii() and ch.isalnum():
            return KeyCode.from_vk(ord(ch.upper()))
    if ch:
        if kd.get("dead"):
            try:
                return KeyCode.from_dead(ch)
            except Exception:
                return KeyCode.from_char(ch)
        return KeyCode.from_char(ch)
    if vk is not None:
        return KeyCode.from_vk(int(vk))
    return None


def label(kd: dict) -> str:
    if not kd:
        return "?"
    name = kd.get("name")
    if name:
        if name.startswith("f") and name[1:].isdigit():
            return name.upper()
        base = name.removesuffix("_l").removesuffix("_r")
        return KEY_LABELS.get(name) or KEY_LABELS.get(base) or name.replace("_", " ").capitalize()
    ch = kd.get("char")
    if ch:
        return ch.upper() if ch.isalpha() else ch
    return f"Tecla {kd.get('vk')}"


_SPACING = {"́": "´", "̀": "`", "̂": "^", "̈": "¨", "̃": "~"}


def _spacing(dead: str) -> str:
    return _SPACING.get(dead, dead)


def compose(items: list[tuple[str, bool]]) -> str:
    """Reconstruye el texto escrito: aplica teclas muertas y retrocesos.

    items: [(carácter, es_tecla_muerta)], '\\b' representa la tecla Borrar.
    [('´', True), ('a', False)] -> 'á'
    """
    out: list[str] = []
    pending: str | None = None
    for c, dead in items:
        if c == "\b":
            if pending is not None:
                pending = None
            elif out:
                out.pop()
            continue
        if dead:
            if pending is not None:
                out.append(_spacing(pending))
            pending = c
            continue
        if pending is not None:
            comb = DEAD_TO_COMBINING.get(pending)
            if comb and c.isalpha():
                out.append(unicodedata.normalize("NFC", c + comb))
            elif c == " ":
                out.append(_spacing(pending))
            else:
                out.append(_spacing(pending) + c)
            pending = None
            continue
        out.append(c)
    if pending is not None:
        out.append(_spacing(pending))
    return "".join(out)
