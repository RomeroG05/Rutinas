"""Atajos globales configurables: una tecla («f8») o una combinación («ctrl+shift+r»).

Se guardan como texto: modificadores y una tecla principal unidos por «+».
  modificadores: ctrl, alt, shift, cmd (tecla Windows / Super)
  tecla principal: f1…f24, pause, scroll_lock, insert, home, end, page_up,
                   page_down, space, una letra (a-z) o un número (0-9)
"""
from __future__ import annotations

import threading
from dataclasses import dataclass

from .keys import modifier_group
from .platform_utils import IS_WINDOWS

MODIFIERS = ("ctrl", "alt", "shift", "cmd")
NAMED_KEYS = {f"f{i}" for i in range(1, 25)} | {
    "pause", "scroll_lock", "insert", "home", "end", "page_up", "page_down", "space",
}
# Sin Ctrl/Alt/Windows solo se admiten teclas que no escriben nada.
SAFE_ALONE = {f"f{i}" for i in range(1, 25)} | {"pause", "scroll_lock", "insert"}

LABELS = {
    "ctrl": "Ctrl", "alt": "Alt", "shift": "Mayús", "cmd": "Windows" if IS_WINDOWS else "Super",
    "pause": "Pausa", "scroll_lock": "Bloq Despl", "insert": "Insert", "home": "Inicio",
    "end": "Fin", "page_up": "RePág", "page_down": "AvPág", "space": "Espacio",
}


class HotkeyError(ValueError):
    pass


@dataclass(frozen=True)
class Hotkey:
    mods: frozenset
    main: str  # nombre de tecla («f8») o carácter («r»)

    @property
    def spec(self) -> str:
        return "+".join([m for m in MODIFIERS if m in self.mods] + [self.main])

    @property
    def label(self) -> str:
        parts = [LABELS[m] for m in MODIFIERS if m in self.mods]
        main = self.main
        parts.append(LABELS.get(main) or (main.upper() if len(main) > 1 or main.isalpha() else main))
        return " + ".join(parts)

    def main_matches(self, kd: dict | None) -> bool:
        if not kd:
            return False
        if self.main in NAMED_KEYS:
            return kd.get("name") == self.main
        ch = kd.get("char")
        if ch and ch.lower() == self.main:
            return True
        # Windows con Ctrl pulsado entrega caracteres de control: se compara el código virtual.
        vk = kd.get("vk")
        return IS_WINDOWS and vk is not None and self.main.isascii() and vk == ord(self.main.upper())


def parse_hotkey(spec: str) -> Hotkey:
    parts = [p.strip().lower() for p in str(spec or "").split("+") if p.strip()]
    if not parts:
        raise HotkeyError("Elige una tecla o una combinación.")
    mods = [p for p in parts if p in MODIFIERS]
    rest = [p for p in parts if p not in MODIFIERS]
    if len(rest) != 1:
        raise HotkeyError("La combinación debe tener una sola tecla principal además de Ctrl, Alt, Mayús o Windows.")
    main = rest[0]
    if main not in NAMED_KEYS and not (len(main) == 1 and main.isascii() and main.isalnum()):
        raise HotkeyError("Esa tecla no se puede usar como atajo. Prueba con F1–F12, una letra o un número.")
    if not ({"ctrl", "alt", "cmd"} & set(mods)) and main not in SAFE_ALONE:
        raise HotkeyError(
            "Una letra, un número o Espacio solos (o con Mayús) se usan al escribir: "
            "combínalos con Ctrl, Alt o Windows, o usa una tecla F."
        )
    return Hotkey(frozenset(mods), main)


def hotkey_label(spec: str) -> str:
    try:
        return parse_hotkey(spec).label
    except HotkeyError:
        return str(spec)


class ComboTracker:
    """Sigue los modificadores pulsados para reconocer combinaciones."""

    def __init__(self):
        self.mods: set[str] = set()

    def press(self, kd: dict | None) -> None:
        group = modifier_group(kd) if kd else None
        if group:
            self.mods.add(group)

    def release(self, kd: dict | None) -> None:
        group = modifier_group(kd) if kd else None
        if group:
            self.mods.discard(group)

    def matches(self, kd: dict | None, hk: Hotkey | None) -> bool:
        """¿La tecla recién pulsada completa el atajo? (con exactamente sus modificadores)"""
        if hk is None or not kd or modifier_group(kd):
            return False
        mods = self.mods - {"altgr"}
        return mods == set(hk.mods) and hk.main_matches(kd)


class GlobalHotkeyListener:
    """Escucha el teclado de todo el sistema y avisa cuando se pulsa un atajo."""

    def __init__(self, on_press_hotkey):
        self.on_press_hotkey = on_press_hotkey  # f(kd, tracker) -> None
        self.tracker = ComboTracker()
        self._listener = None
        self._lock = threading.Lock()

    def start(self) -> None:
        from pynput import keyboard

        from .keys import key_to_dict

        def on_press(key, *args):
            if args and args[-1] is True:  # tecla simulada por la propia app
                return
            kd = key_to_dict(key)
            self.tracker.press(kd)
            try:
                self.on_press_hotkey(kd, self.tracker)
            except Exception:  # pragma: no cover - nunca debe tumbar el oyente
                pass

        def on_release(key, *args):
            if args and args[-1] is True:
                return
            self.tracker.release(key_to_dict(key))

        with self._lock:
            if self._listener is None:
                self._listener = keyboard.Listener(on_press=on_press, on_release=on_release)
                self._listener.daemon = True
                self._listener.start()
