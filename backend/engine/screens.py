"""Monitores: detección, codificación de posiciones y adaptación entre configuraciones.

Cada posición del ratón se guarda así:
    {"x": 2400, "y": 300, "m": 1, "rx": 0.25, "ry": 0.277}
- x, y: coordenada absoluta en el escritorio virtual al grabar.
- m: índice del monitor (en la lista ordenada de izquierda a derecha).
- rx, ry: posición relativa dentro de ese monitor (0..1).

Al reproducir en otra configuración (otra resolución, menos monitores, otro
orden), la posición se recalcula sobre el monitor equivalente.
"""
from __future__ import annotations

import os
from typing import Iterable

from .platform_utils import IS_LINUX, IS_WINDOWS, enable_dpi_awareness

EDGE = 0.12  # franja de borde (12 %) donde se conserva la distancia en píxeles


def _windows_scale(x: int, y: int) -> float:
    try:
        import ctypes
        from ctypes import wintypes

        pt = wintypes.POINT(int(x) + 1, int(y) + 1)
        hmon = ctypes.windll.user32.MonitorFromPoint(pt, 2)
        dx, dy = ctypes.c_uint(), ctypes.c_uint()
        if ctypes.windll.shcore.GetDpiForMonitor(hmon, 0, ctypes.byref(dx), ctypes.byref(dy)) == 0:
            return round(dx.value / 96.0, 3)
    except Exception:
        pass
    return 1.0


def _linux_scale() -> float:
    for var in ("GDK_SCALE", "QT_SCALE_FACTOR"):
        try:
            val = float(os.environ.get(var, ""))
            if val > 0:
                return val
        except ValueError:
            continue
    return 1.0


def _windows_fallback() -> list[dict]:
    import ctypes

    u = ctypes.windll.user32
    return [{"x": 0, "y": 0, "width": u.GetSystemMetrics(0), "height": u.GetSystemMetrics(1),
             "primary": True, "name": "Pantalla"}]


def get_monitors() -> list[dict]:
    """Lista de monitores ordenada de izquierda a derecha (y de arriba a abajo)."""
    enable_dpi_awareness()
    mons: list[dict] = []
    try:
        from screeninfo import get_monitors as _gm

        for m in _gm():
            mons.append({
                "x": int(m.x), "y": int(m.y),
                "width": int(m.width), "height": int(m.height),
                "primary": bool(getattr(m, "is_primary", False)),
                "name": (getattr(m, "name", None) or "").replace("\\\\.\\", ""),
            })
    except Exception:
        mons = []
    if not mons and IS_WINDOWS:
        try:
            mons = _windows_fallback()
        except Exception:
            mons = []
    if not mons:
        mons = [{"x": 0, "y": 0, "width": 1920, "height": 1080, "primary": True, "name": "Pantalla"}]

    # Quita duplicados (modo espejo) y ordena.
    seen, unique = set(), []
    for m in mons:
        key = (m["x"], m["y"], m["width"], m["height"])
        if key not in seen:
            seen.add(key)
            unique.append(m)
    unique.sort(key=lambda m: (m["x"], m["y"]))

    if not any(m["primary"] for m in unique):
        origin = next((m for m in unique if m["x"] <= 0 < m["x"] + m["width"]
                       and m["y"] <= 0 < m["y"] + m["height"]), unique[0])
        origin["primary"] = True
    else:
        found = False
        for m in unique:
            if m["primary"]:
                m["primary"] = not found
                found = True

    for i, m in enumerate(unique):
        m["index"] = i
        m["scale"] = _windows_scale(m["x"], m["y"]) if IS_WINDOWS else (_linux_scale() if IS_LINUX else 1.0)
    return unique


def locate(x: float, y: float, monitors: list[dict]) -> int:
    """Índice del monitor que contiene el punto (o el más cercano)."""
    best, best_d = 0, float("inf")
    for i, m in enumerate(monitors):
        if m["x"] <= x < m["x"] + m["width"] and m["y"] <= y < m["y"] + m["height"]:
            return i
        cx = min(max(x, m["x"]), m["x"] + m["width"] - 1)
        cy = min(max(y, m["y"]), m["y"] + m["height"] - 1)
        d = (cx - x) ** 2 + (cy - y) ** 2
        if d < best_d:
            best, best_d = i, d
    return best


def encode_point(x: float, y: float, monitors: list[dict]) -> dict:
    if not monitors:
        return {"x": round(x), "y": round(y), "m": 0, "rx": 0.5, "ry": 0.5}
    i = locate(x, y, monitors)
    m = monitors[i]
    rx = (x - m["x"]) / max(m["width"], 1)
    ry = (y - m["y"]) / max(m["height"], 1)
    return {
        "x": int(round(x)), "y": int(round(y)), "m": i,
        "rx": round(min(max(rx, 0.0), 1.0), 5),
        "ry": round(min(max(ry, 0.0), 1.0), 5),
    }


def _geometry(monitors: Iterable[dict]) -> list[tuple]:
    return [(m["x"], m["y"], m["width"], m["height"]) for m in monitors]


def same_layout(a: list[dict], b: list[dict]) -> bool:
    return bool(a) and _geometry(a) == _geometry(b)


def _primary_index(monitors: list[dict]) -> int:
    return next((i for i, m in enumerate(monitors) if m.get("primary")), 0)


class PointMapper:
    """Convierte posiciones grabadas en posiciones para la pantalla actual.

    coords:
      - "auto": exacto si la configuración es idéntica; si no, "smart".
      - "smart": cerca de los bordes conserva la distancia al borde (barras de
        direcciones, botón cerrar, barra de tareas); en el centro, proporcional.
      - "proportional": siempre proporcional al tamaño del monitor.
      - "absolute": coordenadas exactas tal cual se grabaron.
    monitor:
      - "auto": cada paso va al monitor equivalente (principal -> principal).
      - número: todos los pasos se llevan a ese monitor.
    """

    def __init__(self, recorded: list[dict], current: list[dict],
                 coords: str = "auto", monitor: str | int = "auto"):
        self.rec = recorded or []
        self.cur = current
        self.coords = coords if coords in ("auto", "smart", "proportional", "absolute") else "auto"
        self.target: int | None = None
        if monitor not in (None, "", "auto"):
            try:
                idx = int(monitor)
                if 0 <= idx < len(current):
                    self.target = idx
            except (TypeError, ValueError):
                self.target = None
        self.identical = same_layout(self.rec, self.cur)

    def _dest_index(self, src_index: int) -> int:
        if self.target is not None:
            return self.target
        if self.identical:
            return src_index
        if 0 <= src_index < len(self.rec) and self.rec[src_index].get("primary"):
            return _primary_index(self.cur)
        # Mismo orden de izquierda a derecha, saltando el principal ya emparejado.
        rec_others = [i for i, m in enumerate(self.rec) if not m.get("primary")]
        cur_others = [i for i, m in enumerate(self.cur) if not m.get("primary")]
        if src_index in rec_others:
            pos = rec_others.index(src_index)
            if pos < len(cur_others):
                return cur_others[pos]
        return _primary_index(self.cur)

    @staticmethod
    def _axis(offset: float, src_len: int, dst_len: int, k: float) -> float:
        if src_len <= 0:
            return 0
        r = offset / src_len
        if r < EDGE:
            v = offset * k
        elif r > 1 - EDGE:
            v = dst_len - (src_len - offset) * k
        else:
            v = r * dst_len
        return min(max(v, 0), dst_len - 1)

    def map(self, p: dict) -> tuple[int, int]:
        mode = self.coords
        if mode == "absolute" or (mode == "auto" and self.identical and self.target is None):
            return int(p["x"]), int(p["y"])
        src_i = int(p.get("m", 0))
        dst = self.cur[self._dest_index(src_i)]
        src = self.rec[src_i] if 0 <= src_i < len(self.rec) else None
        if src is not None and mode in ("auto", "smart"):
            k = (dst.get("scale") or 1.0) / (src.get("scale") or 1.0)
            ox = p["x"] - src["x"]
            oy = p["y"] - src["y"]
            if 0 <= ox < src["width"] and 0 <= oy < src["height"]:
                x = dst["x"] + self._axis(ox, src["width"], dst["width"], k)
                y = dst["y"] + self._axis(oy, src["height"], dst["height"], k)
                return int(round(x)), int(round(y))
        x = dst["x"] + float(p.get("rx", 0.5)) * (dst["width"] - 1)
        y = dst["y"] + float(p.get("ry", 0.5)) * (dst["height"] - 1)
        return int(round(x)), int(round(y))
