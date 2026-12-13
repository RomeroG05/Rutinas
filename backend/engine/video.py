"""Vídeo ligero de la pantalla mientras se graba, para la vista previa del editor.

Formato en disco (una carpeta por rutina):

    frames.bin   JPEG concatenados, uno detrás de otro.
    frames.json  índice: región capturada, tamaño, y por cada fotograma
                 [t, offset, longitud, cursor_x, cursor_y, "teclas", "botones"].
    anchor.jpg   captura de referencia del monitor al empezar (para la IA).

«t» se mide con el mismo reloj que los eventos del grabador (segundos desde que
empezó la grabación), así que el vídeo y los pasos quedan alineados al milisegundo.

Diseño:
- Dos hilos: uno captura con un horario fijo y otro comprime y escribe. Entre
  ellos, una cola de 2 huecos: si la compresión se retrasa se descarta el
  fotograma (y se cuenta) en lugar de acumular memoria. Cada captura en bruto
  de un escritorio de 4K ocupa ~30 MB: la cola acotada es lo que impide que
  una grabación larga llene la RAM.
- Un solo archivo de datos en lugar de miles de JPEG sueltos: menos inodos,
  borrado instantáneo y lectura de un fotograma con un seek.
- Tope de tamaño y de duración: al alcanzarlo se deja de capturar vídeo, pero
  la grabación de la rutina sigue.
"""
from __future__ import annotations

import io
import json
import logging
import math
import os
import queue
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

log = logging.getLogger("engine")

INDEX_FILE = "frames.json"
DATA_FILE = "frames.bin"
ANCHOR_FILE = "anchor.jpg"
FORMAT_VERSION = 1


@dataclass(frozen=True)
class VideoQuality:
    fps: float
    max_width: int
    jpeg_quality: int


QUALITIES: dict[str, VideoQuality] = {
    "low": VideoQuality(fps=5, max_width=960, jpeg_quality=50),      # ~8 MB por minuto
    "medium": VideoQuality(fps=8, max_width=1280, jpeg_quality=60),  # ~25 MB por minuto
    "high": VideoQuality(fps=12, max_width=1920, jpeg_quality=70),   # ~80 MB por minuto
}
MAX_BYTES = 1_500 * 1024 * 1024  # 1,5 GB por grabación
MAX_SECONDS = 60 * 60            # 1 hora de vídeo por grabación

Region = tuple[int, int, int, int]  # x, y, ancho, alto en píxeles físicos
Probe = Callable[[], tuple[int, int, str, str]]  # cursor x, y, teclas, botones


def available() -> str | None:
    """None si se puede capturar la pantalla; si no, el motivo legible."""
    try:
        import mss  # noqa: F401
        from PIL import Image  # noqa: F401
    except Exception as exc:  # pragma: no cover - depende de la instalación
        return f"Falta un componente para el vídeo: {exc}"
    return None


def _mss():
    import mss

    factory = getattr(mss, "MSS", None) or mss.mss  # mss ≥ 10 usa MSS
    return factory()


def _to_jpeg(raw, size: tuple[int, int], max_width: int, quality: int) -> tuple[bytes, tuple[int, int]]:
    from PIL import Image

    img = Image.frombuffer("RGB", size, raw, "raw", "BGRX", 0, 1)
    factor = max(1, math.floor(size[0] / max_width))
    if factor > 1:
        img = img.reduce(factor)  # promedio por bloques: rápido y sin dientes de sierra
    if img.width > max_width:  # ajuste fino hasta el ancho pedido
        img = img.resize((max_width, max(1, round(img.height * max_width / img.width))), Image.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue(), img.size


def grab_jpeg(region: Region, max_width: int = 1600, quality: int = 85) -> bytes:
    """Una captura suelta de una región (la usa el retorno con IA)."""
    x, y, w, h = region
    with _mss() as sct:
        shot = sct.grab({"left": x, "top": y, "width": w, "height": h})
        data, _ = _to_jpeg(shot.raw, shot.size, max_width, quality)
    return data


def grab_image(region: Region, max_width: int = 1280):
    """Captura suelta como imagen de Pillow, sin pasar por JPEG (la visión local la usa
    varias veces por segundo; solo se codifica si hay que enviarla a la IA)."""
    from PIL import Image

    x, y, w, h = region
    with _mss() as sct:
        shot = sct.grab({"left": x, "top": y, "width": w, "height": h})
        img = Image.frombuffer("RGB", shot.size, shot.raw, "raw", "BGRX", 0, 1)
        factor = max(1, math.floor(shot.size[0] / max_width))
        img = img.reduce(factor) if factor > 1 else img.copy()
    return img


class FrameRecorder:
    """Graba la región dada a un ritmo fijo en `folder` hasta que se llama a stop()."""

    def __init__(self, folder: Path, region: Region, quality: VideoQuality, t0: float, probe: Probe,
                 max_bytes: int = MAX_BYTES, max_seconds: float = MAX_SECONDS, grabber=None):
        self.folder = Path(folder)
        self.region = region
        self.q = quality
        self.t0 = t0  # mismo origen (perf_counter) que los eventos grabados
        self.probe = probe
        self.max_bytes = max_bytes
        self.max_seconds = max_seconds
        self._grabber = grabber  # para pruebas: callable(region) -> (raw, (w, h))
        self._queue: queue.Queue = queue.Queue(maxsize=2)
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self.frames: list[list] = []
        self.size: tuple[int, int] = (0, 0)
        self.bytes = 0
        self.dropped = 0
        self.truncated = False
        self.error: str | None = None

    # -- control ----------------------------------------------------------
    def start(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        self._out = open(self.folder / DATA_FILE, "wb")
        self._threads = [
            threading.Thread(target=self._grab_loop, name="video-grab", daemon=True),
            threading.Thread(target=self._encode_loop, name="video-encode", daemon=True),
        ]
        for t in self._threads:
            t.start()

    def stop(self) -> dict | None:
        """Termina, escribe el índice y lo devuelve (None si no hay fotogramas)."""
        self._stop.set()
        for t in self._threads:
            t.join(5)
        try:
            self._out.close()
        except Exception:  # pragma: no cover
            pass
        if not self.frames:
            for name in (DATA_FILE, INDEX_FILE):
                (self.folder / name).unlink(missing_ok=True)
            return None
        index = {
            "version": FORMAT_VERSION,
            "region": list(self.region),
            "width": self.size[0],
            "height": self.size[1],
            "fps": self.q.fps,
            "bytes": self.bytes,
            "dropped": self.dropped,
            "truncated": self.truncated,
            "frames": self.frames,
        }
        tmp = self.folder / (INDEX_FILE + ".tmp")
        tmp.write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, self.folder / INDEX_FILE)
        log.info("Vídeo: %d fotogramas, %.1f MB, %d descartados", len(self.frames), self.bytes / 1e6, self.dropped)
        return index

    # -- hilos ------------------------------------------------------------
    def _grab_loop(self) -> None:
        x, y, w, h = self.region
        box = {"left": x, "top": y, "width": w, "height": h}
        period = 1.0 / self.q.fps
        sct = None
        try:
            if self._grabber is None:
                sct = _mss()
            n = 0
            while not self._stop.is_set():
                due = self.t0 + n * period
                now = time.perf_counter()
                if now < due:
                    if self._stop.wait(due - now):
                        break
                elif now - due > period:  # nos hemos quedado atrás: saltar al hueco actual
                    n = int((now - self.t0) / period)
                    continue
                n += 1
                t = time.perf_counter() - self.t0
                if t > self.max_seconds:
                    self.truncated = True
                    break
                if self._grabber is not None:
                    raw, size = self._grabber(self.region)
                else:
                    shot = sct.grab(box)
                    raw, size = shot.raw, shot.size
                cx, cy, keys, buttons = self.probe()
                try:
                    self._queue.put_nowait((t, raw, size, cx, cy, keys, buttons))
                except queue.Full:
                    self.dropped += 1
        except Exception as exc:  # pragma: no cover - depende del sistema gráfico
            self.error = str(exc)
            log.warning("No se pudo capturar la pantalla: %s", exc)
        finally:
            if sct is not None:
                sct.close()
            self._queue.put(None)

    def _encode_loop(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            t, raw, size, cx, cy, keys, buttons = item
            try:
                data, self.size = _to_jpeg(raw, size, self.q.max_width, self.q.jpeg_quality)
            except Exception as exc:  # pragma: no cover
                self.error = str(exc)
                continue
            if self.bytes + len(data) > self.max_bytes:
                self.truncated = True
                self._stop.set()
                continue
            self._out.write(data)
            self.frames.append([round(t, 4), self.bytes, len(data), int(cx), int(cy), keys, buttons])
            self.bytes += len(data)


# -- lectura -----------------------------------------------------------------

class FrameStore:
    """Lee el vídeo de una carpeta; el índice se guarda en memoria hasta que cambia."""

    _cache: dict[str, tuple[float, dict]] = {}
    _lock = threading.Lock()

    def __init__(self, folder: Path):
        self.folder = Path(folder)

    def index(self) -> dict | None:
        path = self.folder / INDEX_FILE
        try:
            mtime = path.stat().st_mtime
        except OSError:
            return None
        key = str(path)
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[0] == mtime:
                return hit[1]
        data = json.loads(path.read_text(encoding="utf-8"))
        with self._lock:
            self._cache[key] = (mtime, data)
        return data

    def frame(self, n: int) -> bytes | None:
        idx = self.index()
        if not idx or not 0 <= n < len(idx["frames"]):
            return None
        _, off, length, *_ = idx["frames"][n]
        with open(self.folder / DATA_FILE, "rb") as fh:
            fh.seek(off)
            return fh.read(length)

    def anchor(self) -> bytes | None:
        try:
            return (self.folder / ANCHOR_FILE).read_bytes()
        except OSError:
            return None

    @classmethod
    def forget(cls, folder: Path) -> None:
        with cls._lock:
            cls._cache.pop(str(Path(folder) / INDEX_FILE), None)
