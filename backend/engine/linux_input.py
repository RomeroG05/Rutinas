"""Entrada de bajo nivel en Linux para la reproducción.

Dos backends, en este orden:

1. **uinput** (núcleo de Linux): crea un teclado y un ratón virtuales en
   /dev/uinput. Para el sistema son dispositivos físicos: los ve libinput, el
   servidor X, Cinnamon/Muffin y los juegos (también los que leen XInput2 raw
   o evdev). Implementado con ioctl en Python puro: no hace falta compilar
   `python-evdev`. Necesita permiso de escritura en /dev/uinput (regla udev
   que instala el paquete .deb; ver packaging/linux/60-rutinas-uinput.rules).
2. **XTest** (X11): el servidor X inyecta el evento. Se sincroniza con
   XSync tras cada envío para que no se queden eventos en el búfer.

Teclas: se envía el *código físico* de la tecla (como un teclado real), no un
keysym. Para los caracteres se busca en la distribución de teclado activa
(X keymap) qué tecla los produce; los nombres (espacio, flechas, F1…) usan
una tabla fija, porque su posición no depende del idioma. Esto evita el
"préstamo" de keycodes que hace pynput con keysyms que no están en el mapa,
una de las causas de pulsaciones perdidas en Cinnamon.
"""
from __future__ import annotations

import logging
import os
import struct
import time

try:
    import fcntl
except ImportError:  # Windows: el módulo se importa en pruebas, pero uinput no se usa
    fcntl = None  # type: ignore[assignment]

log = logging.getLogger("engine")

UINPUT_PATHS = ("/dev/uinput", "/dev/input/uinput")
DEVICE_PREFIX = "Rutinas"  # el grabador ignora los dispositivos con este nombre

# -- constantes de linux/input-event-codes.h y linux/uinput.h ---------------------
EV_SYN, EV_KEY, EV_REL = 0x00, 0x01, 0x02
SYN_REPORT = 0
REL_X, REL_Y, REL_HWHEEL, REL_WHEEL = 0x00, 0x01, 0x06, 0x08
BTN_LEFT, BTN_RIGHT, BTN_MIDDLE = 0x110, 0x111, 0x112
BUTTONS = {"left": BTN_LEFT, "right": BTN_RIGHT, "middle": BTN_MIDDLE, "x1": 0x113, "x2": 0x114}
BUS_USB = 0x03


def _ioc(direction: int, nr: int, size: int) -> int:
    return (direction << 30) | (size << 16) | (ord("U") << 8) | nr


UI_DEV_CREATE = _ioc(0, 1, 0)
UI_DEV_DESTROY = _ioc(0, 2, 0)
UI_SET_EVBIT = _ioc(1, 100, 4)
UI_SET_KEYBIT = _ioc(1, 101, 4)
UI_SET_RELBIT = _ioc(1, 102, 4)

_EVENT = struct.Struct("@llHHi")  # struct input_event (timeval + type + code + value)
_USER_DEV = struct.Struct("80sHHHHi" + "64i" * 4)  # struct uinput_user_dev

# Teclas con nombre → código evdev (posición física, independiente del idioma).
NAME_CODES = {
    "esc": 1, "backspace": 14, "tab": 15, "enter": 28, "ctrl": 29, "ctrl_l": 29, "shift": 42, "shift_l": 42,
    "shift_r": 54, "alt": 56, "alt_l": 56, "space": 57, "caps_lock": 58,
    "f1": 59, "f2": 60, "f3": 61, "f4": 62, "f5": 63, "f6": 64, "f7": 65, "f8": 66, "f9": 67, "f10": 68,
    "num_lock": 69, "scroll_lock": 70, "f11": 87, "f12": 88, "ctrl_r": 97, "print_screen": 99,
    "alt_r": 100, "alt_gr": 100, "altgr": 100, "home": 102, "up": 103, "page_up": 104, "left": 105,
    "right": 106, "end": 107, "down": 108, "page_down": 109, "insert": 110, "delete": 111, "pause": 119,
    "cmd": 125, "cmd_l": 125, "cmd_r": 126, "menu": 127,
    **{f"f{n}": 183 + n - 13 for n in range(13, 25)},  # F13 = 183 … F24 = 194
}
# Respaldo sin servidor X: distribución QWERTY de EE. UU.
US_CHARS = {c: code for row, first in (("1234567890-=", 2), ("qwertyuiop[]", 16), ("asdfghjkl;'`", 30),
                                       ("\\zxcvbnm,./", 43)) for code, c in enumerate(row, first)}
US_SHIFTED = dict(zip('!@#$%^&*()_+{}:"~|<>?', "1234567890-=[];'`\\,./"))


def uinput_path() -> str | None:
    """Ruta de /dev/uinput si se puede escribir en ella; None si no."""
    for path in UINPUT_PATHS:
        if os.path.exists(path) and os.access(path, os.W_OK):
            return path
    return None


def uinput_status() -> dict:
    exists = any(os.path.exists(p) for p in UINPUT_PATHS)
    writable = uinput_path() is not None
    return {"available": exists, "writable": writable}


class UInputDevice:
    """Un dispositivo virtual de uinput con las teclas, botones y ejes indicados."""

    def __init__(self, name: str, keys: list[int], rels: list[int], path: str):
        self.fd = os.open(path, os.O_WRONLY | os.O_NONBLOCK)
        try:
            if keys:
                fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
                for code in keys:
                    fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
            if rels:
                fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_REL)
                for code in rels:
                    fcntl.ioctl(self.fd, UI_SET_RELBIT, code)
            zeros = [0] * 256
            os.write(self.fd, _USER_DEV.pack(name.encode()[:79], BUS_USB, 0x1209, 0x5254, 1, 0, *zeros))
            fcntl.ioctl(self.fd, UI_DEV_CREATE)
        except Exception:
            os.close(self.fd)
            raise

    def emit(self, events: list[tuple[int, int, int]]) -> None:
        """Escribe los eventos y un SYN_REPORT en una sola llamada (llegan juntos)."""
        now = time.time()
        sec, usec = int(now), int((now % 1) * 1_000_000)
        data = b"".join(_EVENT.pack(sec, usec, t, c, v) for t, c, v in events)
        data += _EVENT.pack(sec, usec, EV_SYN, SYN_REPORT, 0)
        os.write(self.fd, data)

    def close(self) -> None:
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        finally:
            os.close(self.fd)


class _XKeymap:
    """Consulta la distribución de teclado activa del servidor X (si hay)."""

    def __init__(self):
        self.display = None
        try:
            from Xlib.display import Display

            self.display = Display()
        except Exception:
            self.display = None

    def keycode(self, keysym: int) -> int:
        if self.display is None or not keysym:
            return 0
        try:
            return int(self.display.keysym_to_keycode(keysym))
        except Exception:
            return 0

    def close(self):
        if self.display is not None:
            try:
                self.display.close()
            except Exception:
                pass


def char_keysym(ch: str) -> int:
    o = ord(ch)
    return o if 0x20 <= o <= 0xFF else 0x01000000 + o


class LinuxInput:
    """Teclado y ratón de bajo nivel para Linux: uinput si se puede, si no XTest."""

    SETTLE = 0.35  # s: tiempo para que udev y X registren el dispositivo nuevo

    def __init__(self, prefer_uinput: bool = True):
        self.backend = "none"
        self._kbd: UInputDevice | None = None
        self._mouse: UInputDevice | None = None
        self._keymap = _XKeymap()
        self._xtest = None
        path = uinput_path() if prefer_uinput else None
        if path:
            try:
                keys = sorted(set(range(1, 249)))
                self._kbd = UInputDevice(f"{DEVICE_PREFIX} teclado virtual", keys, [], path)
                self._mouse = UInputDevice(f"{DEVICE_PREFIX} ratón virtual", list(BUTTONS.values()),
                                           [REL_X, REL_Y, REL_WHEEL, REL_HWHEEL], path)
                self.backend = "uinput"
                # Sin esta espera, los primeros eventos se pierden mientras el sistema
                # da de alta los dispositivos (causa típica de «la primera tecla no va»).
                time.sleep(self.SETTLE)
            except OSError as exc:
                log.warning("uinput no disponible (%s); se usa XTest", exc)
                self._close_uinput()
        if self.backend == "none" and self._keymap.display is not None:
            self._xtest = self._keymap.display
            self.backend = "xtest"
        log.info("Entrada de Linux: %s", self.backend)

    # -- teclas ---------------------------------------------------------------
    def evdev_code(self, kd: dict) -> int | None:
        """Código físico de la tecla (evdev), según la distribución de teclado activa."""
        name = kd.get("name")
        if name:
            return NAME_CODES.get(name)
        ch = kd.get("char")
        if ch:
            xkc = self._keymap.keycode(char_keysym(ch))
            if xkc >= 8:
                return xkc - 8  # en X con evdev/libinput: keycode X = código evdev + 8
            low = ch.lower()
            return US_CHARS.get(low) or US_CHARS.get(US_SHIFTED.get(ch, ""))
        return None

    def key(self, kd: dict, down: bool) -> bool:
        """True si se envió; False si no se sabe qué tecla física es (usar respaldo)."""
        code = self.evdev_code(kd)
        if code is None:
            return False
        if self._kbd is not None:
            self._kbd.emit([(EV_KEY, code, 1 if down else 0)])
            return True
        if self._xtest is not None:
            from Xlib import X
            from Xlib.ext import xtest

            xtest.fake_input(self._xtest, X.KeyPress if down else X.KeyRelease, code + 8)
            self._xtest.sync()
            return True
        return False

    # -- ratón ------------------------------------------------------------------
    def button(self, name: str, down: bool) -> bool:
        if self._mouse is not None:
            self._mouse.emit([(EV_KEY, BUTTONS.get(name, BTN_LEFT), 1 if down else 0)])
            return True
        if self._xtest is not None:
            from Xlib import X
            from Xlib.ext import xtest

            xtest.fake_input(self._xtest, X.ButtonPress if down else X.ButtonRelease,
                             {"left": 1, "middle": 2, "right": 3, "x1": 8, "x2": 9}.get(name, 1))
            self._xtest.sync()
            return True
        return False

    def move_relative(self, dx: int, dy: int) -> bool:
        if not dx and not dy:
            return True
        if self._mouse is not None:
            events = []
            if dx:
                events.append((EV_REL, REL_X, int(dx)))
            if dy:
                events.append((EV_REL, REL_Y, int(dy)))
            self._mouse.emit(events)
            return True
        if self._xtest is not None:
            from Xlib import X
            from Xlib.ext import xtest

            xtest.fake_input(self._xtest, X.MotionNotify, detail=True, x=int(dx), y=int(dy))
            self._xtest.sync()
            return True
        return False

    def wheel(self, dx: int, dy: int) -> bool:
        if self._mouse is not None:
            events = []
            if dy:
                events.append((EV_REL, REL_WHEEL, int(dy)))
            if dx:
                events.append((EV_REL, REL_HWHEEL, int(dx)))
            if events:
                self._mouse.emit(events)
            return True
        if self._xtest is not None:
            from Xlib import X
            from Xlib.ext import xtest

            for amount, pos, neg in ((dy, 4, 5), (dx, 7, 6)):
                for _ in range(abs(int(amount))):
                    btn = pos if amount > 0 else neg
                    xtest.fake_input(self._xtest, X.ButtonPress, btn)
                    xtest.fake_input(self._xtest, X.ButtonRelease, btn)
            self._xtest.sync()
            return True
        return False

    # -- cierre -----------------------------------------------------------------
    def _close_uinput(self):
        for dev in (self._kbd, self._mouse):
            if dev is not None:
                try:
                    dev.close()
                except OSError:
                    pass
        self._kbd = self._mouse = None

    def close(self) -> None:
        self._close_uinput()
        self._keymap.close()
        self._xtest = None
