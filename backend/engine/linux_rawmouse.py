"""Movimiento relativo del ratón físico en Linux (X11) con XInput2 «raw motion».

Es el equivalente a Raw Input de Windows. Antes, en Linux la cámara se
calculaba restando posiciones del cursor, pero los juegos recentran el cursor
en cada fotograma (XWarpPointer) y esas recolocaciones anulaban el giro: la
cámara se grababa casi quieta. Los eventos XI_RawMotion llevan el
desplazamiento real del ratón, sin aceleración y aunque el cursor esté
bloqueado o escondido.

Implementado con ctypes sobre libX11 y libXi (instaladas en cualquier
escritorio X11). Usa su propia conexión con el servidor X en su propio hilo.
Se ignoran los dispositivos virtuales (XTEST y los de Rutinas) para no grabar
lo que la propia app inyecta.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import logging
import select
import threading
from ctypes import POINTER, Structure, byref, c_char_p, c_double, c_int, c_ubyte, c_uint, c_ulong, c_void_p
from typing import Callable

log = logging.getLogger("engine")

GenericEvent = 35
XI_RawMotion = 17
XIAllDevices, XIAllMasterDevices = 0, 1


class XIEventMask(Structure):
    _fields_ = [("deviceid", c_int), ("mask_len", c_int), ("mask", POINTER(c_ubyte))]


class XGenericEventCookie(Structure):
    _fields_ = [("type", c_int), ("serial", c_ulong), ("send_event", c_int), ("display", c_void_p),
                ("extension", c_int), ("evtype", c_int), ("cookie", c_uint), ("data", c_void_p)]


class XIValuatorState(Structure):
    _fields_ = [("mask_len", c_int), ("mask", POINTER(c_ubyte)), ("values", POINTER(c_double))]


class XIRawEvent(Structure):
    _fields_ = [("type", c_int), ("serial", c_ulong), ("send_event", c_int), ("display", c_void_p),
                ("extension", c_int), ("evtype", c_int), ("time", c_ulong), ("deviceid", c_int),
                ("sourceid", c_int), ("detail", c_int), ("flags", c_int), ("valuators", XIValuatorState),
                ("raw_values", POINTER(c_double))]


class XIDeviceInfo(Structure):
    _fields_ = [("deviceid", c_int), ("name", c_char_p), ("use", c_int), ("attachment", c_int),
                ("enabled", c_int), ("num_classes", c_int), ("classes", c_void_p)]


XEvent = c_ubyte * 192  # union _XEvent: 24 longs en 64 bits


def parse_raw(mask: bytes, raw_values: list[float]) -> tuple[float, float]:
    """Valores de los ejes 0 (x) y 1 (y) de un XIRawEvent; los ausentes valen 0."""
    dx = dy = 0.0
    k = 0
    for axis in range(len(mask) * 8):
        if mask[axis >> 3] & (1 << (axis & 7)):
            if k >= len(raw_values):
                break
            if axis == 0:
                dx = raw_values[k]
            elif axis == 1:
                dy = raw_values[k]
            k += 1
            if axis >= 1:
                break
    return dx, dy


def _load():
    x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
    xi = ctypes.CDLL(ctypes.util.find_library("Xi") or "libXi.so.6")
    x11.XOpenDisplay.restype = c_void_p
    x11.XOpenDisplay.argtypes = (c_char_p,)
    x11.XDefaultRootWindow.restype = c_ulong
    x11.XDefaultRootWindow.argtypes = (c_void_p,)
    x11.XQueryExtension.argtypes = (c_void_p, c_char_p, POINTER(c_int), POINTER(c_int), POINTER(c_int))
    x11.XConnectionNumber.argtypes = (c_void_p,)
    x11.XPending.argtypes = (c_void_p,)
    x11.XNextEvent.argtypes = (c_void_p, c_void_p)
    x11.XGetEventData.argtypes = (c_void_p, POINTER(XGenericEventCookie))
    x11.XFreeEventData.argtypes = (c_void_p, POINTER(XGenericEventCookie))
    x11.XFlush.argtypes = (c_void_p,)
    x11.XCloseDisplay.argtypes = (c_void_p,)
    xi.XISelectEvents.argtypes = (c_void_p, c_ulong, POINTER(XIEventMask), c_int)
    xi.XIQueryDevice.restype = POINTER(XIDeviceInfo)
    xi.XIQueryDevice.argtypes = (c_void_p, c_int, POINTER(c_int))
    xi.XIFreeDeviceInfo.argtypes = (POINTER(XIDeviceInfo),)
    return x11, xi


class XIRawMouseCapture:
    """Capta el movimiento relativo del ratón físico (X11, XInput2).

    on_delta(dx, dy) se llama desde un hilo propio con cada lectura.
    """

    def __init__(self, on_delta: Callable[[int, int], None]):
        self.on_delta = on_delta
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None
        self.error: str | None = None
        self.include_injected = False  # solo para pruebas: también XTEST

    def start(self) -> bool:
        self._thread = threading.Thread(target=self._run, name="xi-raw-mouse", daemon=True)
        self._thread.start()
        self._ready.wait(2)
        return self.error is None and self._ready.is_set()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(1.0)

    def _virtual_ids(self, xi, dpy) -> set[int]:
        n = c_int(0)
        info = xi.XIQueryDevice(dpy, XIAllDevices, byref(n))
        ids = set()
        try:
            for i in range(n.value):
                name = (info[i].name or b"").decode("utf-8", "replace")
                if "XTEST" in name or name.startswith("Rutinas"):
                    ids.add(info[i].deviceid)
        finally:
            xi.XIFreeDeviceInfo(info)
        return ids

    def _run(self):
        try:
            x11, xi = _load()
            dpy = x11.XOpenDisplay(None)
            if not dpy:
                raise OSError("No se pudo abrir la pantalla X")
            opcode, ev, err = c_int(), c_int(), c_int()
            if not x11.XQueryExtension(dpy, b"XInputExtension", byref(opcode), byref(ev), byref(err)):
                x11.XCloseDisplay(dpy)
                raise OSError("El servidor X no tiene XInput2")
            skip = set() if self.include_injected else self._virtual_ids(xi, dpy)
            mask = (c_ubyte * 3)()
            mask[XI_RawMotion >> 3] |= 1 << (XI_RawMotion & 7)
            evmask = XIEventMask(XIAllMasterDevices, 3, ctypes.cast(mask, POINTER(c_ubyte)))
            xi.XISelectEvents(dpy, x11.XDefaultRootWindow(dpy), byref(evmask), 1)
            x11.XFlush(dpy)
        except Exception as exc:
            self.error = str(exc)
            log.warning("XInput2 raw no disponible: %s", exc)
            self._ready.set()
            return
        self._ready.set()
        fd = x11.XConnectionNumber(dpy)
        event = XEvent()
        cookie = XGenericEventCookie.from_buffer(event)
        acc_x = acc_y = 0.0
        try:
            while not self._stop.is_set():
                if not x11.XPending(dpy):
                    select.select([fd], [], [], 0.1)
                    continue
                x11.XNextEvent(dpy, byref(event))
                if cookie.type != GenericEvent or cookie.extension != opcode.value:
                    continue
                if not x11.XGetEventData(dpy, byref(cookie)):
                    continue
                try:
                    if cookie.evtype != XI_RawMotion:
                        continue
                    raw = ctypes.cast(cookie.data, POINTER(XIRawEvent)).contents
                    if raw.sourceid in skip:
                        continue
                    n = raw.valuators.mask_len
                    mask_bytes = bytes(raw.valuators.mask[i] for i in range(n))
                    count = sum(bin(b).count("1") for b in mask_bytes)
                    values = [raw.raw_values[i] for i in range(min(count, 2))]
                    dx, dy = parse_raw(mask_bytes, values)
                    acc_x += dx
                    acc_y += dy
                    ix, iy = int(acc_x), int(acc_y)  # se conservan los decimales para la siguiente lectura
                    if ix or iy:
                        acc_x -= ix
                        acc_y -= iy
                        self.on_delta(ix, iy)
                finally:
                    x11.XFreeEventData(dpy, byref(cookie))
        finally:
            x11.XCloseDisplay(dpy)
