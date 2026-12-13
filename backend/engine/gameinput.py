"""Entrada de bajo nivel para el modo «Juegos (tiempo exacto)».

Los juegos bloquean el cursor en el centro y leen el movimiento *relativo* del
ratón, así que no sirve guardar posiciones de pantalla:

- Grabación (Windows): Raw Input entrega lo que el ratón físico se ha movido,
  aunque el cursor esté bloqueado o escondido.
- Reproducción (Windows): SendInput con movimientos relativos y teclas por
  código de exploración (scan code), que es lo que leen DirectInput y Raw Input.
- Grabación (Linux, X11): XInput2 «raw motion» (engine/linux_rawmouse.py).
- Reproducción (Linux): teclado y ratón virtuales del núcleo (uinput) o, si no
  hay permiso, XTest sincronizado (engine/linux_input.py).
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

from .platform_utils import IS_LINUX, IS_WINDOWS

log = logging.getLogger("engine")
MOUSE_BUTTONS = ("left", "right", "middle", "x1", "x2")


# ---------------------------------------------------------------------------
# Precisión del reloj
# ---------------------------------------------------------------------------
class precise_timer:
    """En Windows sube la resolución del temporizador a 1 ms mientras dura el bloque."""

    def __enter__(self):
        if IS_WINDOWS:
            try:
                import ctypes

                ctypes.WinDLL("winmm").timeBeginPeriod(1)
            except Exception:  # pragma: no cover
                pass
        return self

    def __exit__(self, *exc):
        if IS_WINDOWS:
            try:
                import ctypes

                ctypes.WinDLL("winmm").timeEndPeriod(1)
            except Exception:  # pragma: no cover
                pass
        return False


# ---------------------------------------------------------------------------
# Windows: estructuras de ctypes
# ---------------------------------------------------------------------------
if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    ULONG_PTR = ctypes.c_size_t

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]

    INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
    MOUSEEVENTF_MOVE = 0x0001
    MOUSEEVENTF_MOVE_NOCOALESCE = 0x2000
    MOUSEEVENTF_VIRTUALDESK, MOUSEEVENTF_ABSOLUTE = 0x4000, 0x8000
    SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79
    WIN_MOUSE_BUTTONS = {
        "left": (0x0002, 0x0004, 0), "right": (0x0008, 0x0010, 0), "middle": (0x0020, 0x0040, 0),
        "x1": (0x0080, 0x0100, 1), "x2": (0x0080, 0x0100, 2),
    }
    KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE = 0x0001, 0x0002, 0x0008
    MAPVK_VK_TO_VSC_EX = 4

    user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
    user32.SendInput.restype = wintypes.UINT
    user32.GetSystemMetrics.argtypes = (ctypes.c_int,)
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.MapVirtualKeyW.argtypes = (wintypes.UINT, wintypes.UINT)
    user32.MapVirtualKeyW.restype = wintypes.UINT
    user32.VkKeyScanW.argtypes = (wintypes.WCHAR,)
    user32.VkKeyScanW.restype = ctypes.c_short

    # Raw Input
    class RAWINPUTDEVICE(ctypes.Structure):
        _fields_ = [("usUsagePage", wintypes.USHORT), ("usUsage", wintypes.USHORT),
                    ("dwFlags", wintypes.DWORD), ("hwndTarget", wintypes.HWND)]

    class RAWINPUTHEADER(ctypes.Structure):
        _fields_ = [("dwType", wintypes.DWORD), ("dwSize", wintypes.DWORD),
                    ("hDevice", wintypes.HANDLE), ("wParam", wintypes.WPARAM)]

    class _RAWMOUSEBUTTONS(ctypes.Structure):
        _fields_ = [("usButtonFlags", wintypes.USHORT), ("usButtonData", wintypes.USHORT)]

    class _RAWMOUSEUNION(ctypes.Union):
        _fields_ = [("ulButtons", wintypes.ULONG), ("s", _RAWMOUSEBUTTONS)]

    class RAWMOUSE(ctypes.Structure):
        _fields_ = [("usFlags", wintypes.USHORT), ("u", _RAWMOUSEUNION), ("ulRawButtons", wintypes.ULONG),
                    ("lLastX", wintypes.LONG), ("lLastY", wintypes.LONG), ("ulExtraInformation", wintypes.ULONG)]

    class RAWINPUT(ctypes.Structure):
        _fields_ = [("header", RAWINPUTHEADER), ("mouse", RAWMOUSE)]

    RIM_TYPEMOUSE = 0
    RID_INPUT = 0x10000003
    RIDEV_INPUTSINK, RIDEV_REMOVE = 0x00000100, 0x00000001
    WM_INPUT, WM_QUIT = 0x00FF, 0x0012
    HWND_MESSAGE = wintypes.HWND(-3)
    MOUSE_MOVE_ABSOLUTE = 0x01

    user32.CreateWindowExW.argtypes = (wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                       wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID)
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.RegisterRawInputDevices.argtypes = (ctypes.POINTER(RAWINPUTDEVICE), wintypes.UINT, wintypes.UINT)
    user32.GetRawInputData.argtypes = (wintypes.HANDLE, wintypes.UINT, wintypes.LPVOID,
                                       ctypes.POINTER(wintypes.UINT), wintypes.UINT)
    user32.GetRawInputData.restype = wintypes.UINT
    user32.GetMessageW.argtypes = (ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT)
    user32.PostThreadMessageW.argtypes = (wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.DestroyWindow.argtypes = (wintypes.HWND,)
    user32.DispatchMessageW.argtypes = (ctypes.POINTER(wintypes.MSG),)

    def _send(*inputs) -> None:
        arr = (INPUT * len(inputs))(*inputs)
        ctypes.set_last_error(0)
        sent = user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))
        if sent != len(inputs):
            code = ctypes.get_last_error()
            raise OSError(f"Windows solo aceptó {sent} de {len(inputs)} eventos de entrada (SendInput, código {code}).")

    def _mouse_input(dx: int, dy: int, flags: int, data: int = 0) -> INPUT:
        return INPUT(type=INPUT_MOUSE, u=_INPUTUNION(mi=MOUSEINPUT(dx, dy, data, flags, 0, 0)))

    def _absolute_move(x: int, y: int) -> INPUT:
        left = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
        top = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
        width = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
        height = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
        if width <= 0 or height <= 0:
            raise OSError("Windows no devolvió las dimensiones del escritorio para colocar el cursor.")
        flags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK | MOUSEEVENTF_MOVE_NOCOALESCE
        return _mouse_input(_absolute_axis(x - left, width), _absolute_axis(y - top, height), flags)


def _absolute_axis(offset: int, length: int) -> int:
    # Se usa el centro del píxel para evitar que el redondeo caiga en el anterior.
    pixel = max(0, min(offset, length - 1))
    return ((2 * pixel + 1) * 65536) // (2 * length)


# ---------------------------------------------------------------------------
# Grabación del movimiento relativo
# ---------------------------------------------------------------------------
class RawMouseCapture:
    """Capta el movimiento relativo del ratón físico (Windows, Raw Input).

    on_delta(dx, dy) se llama desde un hilo propio con cada lectura del ratón.
    """

    def __init__(self, on_delta: Callable[[int, int], None]):
        self.on_delta = on_delta
        self._thread: threading.Thread | None = None
        self._tid = 0
        self._ready = threading.Event()
        self.error: str | None = None
        self.include_injected = False  # solo para pruebas: también lo que envía la propia app

    def start(self) -> bool:
        if not IS_WINDOWS:
            return False
        self._thread = threading.Thread(target=self._run, name="raw-mouse", daemon=True)
        self._thread.start()
        self._ready.wait(2)
        return self.error is None

    def _run(self):
        try:
            self._tid = kernel32.GetCurrentThreadId()
            hwnd = user32.CreateWindowExW(0, "STATIC", "rutinas-raw", 0, 0, 0, 0, 0, HWND_MESSAGE, None, None, None)
            if not hwnd:
                raise OSError(ctypes.get_last_error(), "CreateWindowExW")
            dev = RAWINPUTDEVICE(0x01, 0x02, RIDEV_INPUTSINK, hwnd)  # ratón genérico
            if not user32.RegisterRawInputDevices(ctypes.byref(dev), 1, ctypes.sizeof(RAWINPUTDEVICE)):
                raise OSError(ctypes.get_last_error(), "RegisterRawInputDevices")
        except Exception as exc:
            self.error = str(exc)
            log.warning("Raw Input no disponible: %s", exc)
            self._ready.set()
            return
        self._ready.set()
        msg = wintypes.MSG()
        buf = RAWINPUT()
        size = wintypes.UINT(ctypes.sizeof(RAWINPUT))
        hdr = ctypes.sizeof(RAWINPUTHEADER)
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_INPUT:
                    size.value = ctypes.sizeof(RAWINPUT)
                    got = user32.GetRawInputData(msg.lParam, RID_INPUT, ctypes.byref(buf), ctypes.byref(size), hdr)
                    if (got != 0xFFFFFFFF and buf.header.dwType == RIM_TYPEMOUSE
                            and (buf.header.hDevice or self.include_injected)
                            and not (buf.mouse.usFlags & MOUSE_MOVE_ABSOLUTE)):
                        dx, dy = buf.mouse.lLastX, buf.mouse.lLastY
                        if dx or dy:
                            self.on_delta(dx, dy)
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            dev = RAWINPUTDEVICE(0x01, 0x02, RIDEV_REMOVE, None)
            user32.RegisterRawInputDevices(ctypes.byref(dev), 1, ctypes.sizeof(RAWINPUTDEVICE))
            user32.DestroyWindow(hwnd)

    def stop(self):
        if self._thread and self._tid:
            user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            self._thread.join(1.0)


def raw_mouse_capture(on_delta: Callable[[int, int], None]):
    """Captura del ratón físico en relativo para este sistema (o None)."""
    if IS_WINDOWS:
        return RawMouseCapture(on_delta)
    if IS_LINUX:
        from .linux_rawmouse import XIRawMouseCapture

        return XIRawMouseCapture(on_delta)
    return None


# ---------------------------------------------------------------------------
# Reproducción
# ---------------------------------------------------------------------------
def _vk_for(kd: dict) -> int | None:
    """Código virtual de Windows para una tecla guardada."""
    if kd.get("vk") is not None and not kd.get("name"):
        return int(kd["vk"])
    name = kd.get("name")
    if name:
        from pynput.keyboard import Key

        k = getattr(Key, "alt_gr" if name == "altgr" else name, None)
        vk = getattr(getattr(k, "value", None), "vk", None)
        return int(vk) if vk is not None else None
    ch = kd.get("char")
    if ch and len(ch) == 1 and ch.isascii() and ch.isalnum():
        return ord(ch.upper())
    if ch:
        res = user32.VkKeyScanW(ch)
        return res & 0xFF if res != -1 and res & 0xFF != 0xFF else None
    return None


def mouse_button(buttons, name):
    button = getattr(buttons, name or "left", None)
    if button is None and name in ("x1", "x2"):
        button = getattr(buttons, {"x1": "button8", "x2": "button9"}[name], None)
        if button is None:
            raise ValueError(f"Este sistema no puede reproducir el botón lateral {name.upper()}.")
    return button if button is not None else buttons.left


class GameOutput:
    """Envía pulsaciones y movimientos relativos como los produce el hardware.

    Windows: SendInput por código de exploración. Linux: uinput o XTest
    (LinuxInput). pynput queda solo como último respaldo.
    """

    def __init__(self, keyboard_controller=None, mouse_controller=None, linux=None):
        self.kb = keyboard_controller  # respaldo (pynput) para teclas sin código
        self.mouse = mouse_controller
        self._display = None
        self.linux = linux
        if self.linux is None and IS_LINUX:
            try:
                from .linux_input import LinuxInput

                self.linux = LinuxInput()
            except Exception as exc:  # pragma: no cover - depende del sistema
                log.warning("Entrada de bajo nivel de Linux no disponible: %s", exc)

    @property
    def backend(self) -> str:
        if IS_WINDOWS:
            return "sendinput"
        return getattr(self.linux, "backend", "pynput")

    @property
    def has_keycodes(self) -> bool:
        """True si las teclas se envían por código físico (no por keysym de pynput)."""
        return IS_WINDOWS or self.backend in ("uinput", "xtest")

    # -- teclado --------------------------------------------------------------
    def key(self, kd: dict, down: bool, fallback_key=None) -> None:
        if IS_WINDOWS:
            vk = _vk_for(kd)
            if vk:
                sc = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC_EX)
                if sc:
                    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if not down else 0)
                    if (sc >> 8) in (0xE0, 0xE1):
                        flags |= KEYEVENTF_EXTENDEDKEY
                    _send(INPUT(type=INPUT_KEYBOARD, u=_INPUTUNION(ki=KEYBDINPUT(vk, sc & 0xFF, flags, 0, 0))))
                    return
        elif self.linux is not None and self.linux.key(kd, down):
            return
        if fallback_key is None and self.kb is not None:
            from .keys import dict_to_key

            fallback_key = dict_to_key(kd)
        if self.kb is not None and fallback_key is not None:
            (self.kb.press if down else self.kb.release)(fallback_key)

    def button(self, name: str, down: bool, position: tuple[int, int] | None = None) -> None:
        if IS_WINDOWS:
            press, release, data = WIN_MOUSE_BUTTONS.get(name, WIN_MOUSE_BUTTONS["left"])
            event = _mouse_input(0, 0, press if down else release, data)
            if position is None:
                _send(event)
            else:
                _send(_absolute_move(*position), event)
            return
        if position is not None:
            self.move_absolute(*position)
        if self.linux is not None and self.linux.button(name, down):
            return
        if self.mouse is not None:
            from pynput.mouse import Button

            btn = mouse_button(Button, name)
            (self.mouse.press if down else self.mouse.release)(btn)

    def wheel(self, dx: int, dy: int) -> None:
        if self.linux is not None and self.linux.wheel(dx, dy):
            return
        if self.mouse is not None:
            self.mouse.scroll(int(dx), int(dy))

    # -- ratón ---------------------------------------------------------------
    def move_absolute(self, x: int, y: int) -> None:
        if IS_WINDOWS:
            _send(_absolute_move(x, y))
        elif self.mouse is not None:
            self.mouse.position = x, y

    def move_relative(self, dx: int, dy: int) -> None:
        if not dx and not dy:
            return
        if IS_WINDOWS:
            _send(_mouse_input(int(dx), int(dy), MOUSEEVENTF_MOVE))
            return
        if self.linux is not None and self.linux.move_relative(dx, dy):
            return
        try:
            from Xlib import X
            from Xlib.display import Display
            from Xlib.ext import xtest

            if self._display is None:
                self._display = Display()
            xtest.fake_input(self._display, X.MotionNotify, detail=True, x=int(dx), y=int(dy))
            self._display.sync()
        except Exception as exc:  # pragma: no cover
            log.warning("No se pudo mover el ratón en relativo: %s", exc)

    def close(self):
        if self.linux is not None:
            try:
                self.linux.close()
            except Exception:
                pass
            self.linux = None
        if self._display is not None:
            try:
                self._display.close()
            except Exception:
                pass
            self._display = None


def time_now() -> float:
    return time.perf_counter()
