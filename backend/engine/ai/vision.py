"""Visión local, sin IA: alinea la cámara en milisegundos y dice si ya se está en el inicio.

Por qué: preguntar a un modelo cuesta segundos por intento y los modelos no saben
cuántas «cuentas» del ratón equivalen a un píxel. El giro de cámara es un problema
geométrico que se resuelve en local:

- **Correlación de fase** (FFT): mide cuánto se ha desplazado la imagen actual respecto
  a la del punto de inicio, con precisión de décimas de píxel, en ~2 ms.
- **Máscara del HUD**: lo que no cambia nunca durante la grabación (vida, minimapa,
  mira…) no se mueve al girar y engañaría a la medida; se descarta usando el propio
  vídeo de la grabación.
- **Calibración**: la relación cuentas → píxeles se mide sola con un giro pequeño de
  prueba y se recuerda para la siguiente vez.
- **Parecido**: correlación normalizada con la captura de inicio. El umbral sale de la
  propia grabación (lo que se parecen los primeros instantes, aún sin moverse).

La IA solo se usa si, con la cámara ya alineada, la escena sigue sin parecerse (el
personaje está en otro sitio) o si el giro es tan grande que no hay nada en común.
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Callable

import numpy as np
from PIL import Image, ImageFilter

WIDTH = 320            # ancho de análisis: rápido y de sobra para medir el giro
DEFAULT_THRESHOLD = 0.8
MIN_PEAK = 0.05        # por debajo, la correlación no encontró nada en común (giro enorme)


def to_gray(img, width: int = WIDTH) -> np.ndarray:
    """JPEG (bytes) o imagen de Pillow → matriz en gris de `width` de ancho."""
    if isinstance(img, (bytes, bytearray)):
        img = Image.open(io.BytesIO(img))
    im = img.convert("L")
    w, h = im.size
    factor = max(1, w // (width * 2))
    if factor > 1:
        im = im.reduce(factor)
    im = im.resize((width, max(8, round(h * width / w))), Image.BILINEAR)
    return np.asarray(im, dtype=np.float32)


def _window(h: int, w: int) -> np.ndarray:
    return np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)


def static_mask(frames: list[np.ndarray], threshold: float = 6.0) -> np.ndarray | None:
    """Peso 0 donde la imagen no cambió en toda la grabación (HUD), 1 donde sí."""
    if len(frames) < 4:
        return None
    std = np.stack(frames).std(axis=0)
    dynamic = (std > threshold).astype(np.float32)
    if dynamic.mean() < 0.25:  # casi no hubo movimiento: la máscara no sería fiable
        return None
    img = Image.fromarray((dynamic * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(2))
    return np.asarray(img, dtype=np.float32) / 255.0


def _subpixel(r: np.ndarray, y: int, x: int) -> tuple[float, float]:
    h, w = r.shape

    def fit(m1, c, p1):
        den = m1 - 2 * c + p1
        return 0.0 if abs(den) < 1e-9 else 0.5 * (m1 - p1) / den

    fy = fit(r[(y - 1) % h, x], r[y, x], r[(y + 1) % h, x])
    fx = fit(r[y, (x - 1) % w], r[y, x], r[y, (x + 1) % w])
    return y + fy, x + fx


@dataclass
class Shift:
    dx: float      # px (a WIDTH de ancho): cuánto se ha movido la escena en la imagen actual
    dy: float
    peak: float    # fuerza de la correlación; < MIN_PEAK = sin nada en común

    @property
    def lost(self) -> bool:
        return self.peak < MIN_PEAK


class Vision:
    """Compara capturas con la del punto de inicio."""

    def __init__(self, anchor, mask: np.ndarray | None = None, threshold: float = DEFAULT_THRESHOLD):
        self.ref = to_gray(anchor)
        h, w = self.ref.shape
        weight = _window(h, w)
        if mask is not None and mask.shape == (h, w):
            weight = weight * mask
        self.weight = weight
        self.threshold = threshold
        self._ref_p = self._prep(self.ref)
        self._ref_f = np.fft.rfft2(self._ref_p)

    def _prep(self, g: np.ndarray) -> np.ndarray:
        wsum = float(self.weight.sum()) or 1.0
        mean = float((g * self.weight).sum()) / wsum
        return (g - mean) * self.weight

    def gray(self, img) -> np.ndarray:
        g = to_gray(img)
        if g.shape != self.ref.shape:  # otra resolución: se ajusta al tamaño de la referencia
            g = np.asarray(Image.fromarray(g.astype(np.uint8)).resize(self.ref.shape[::-1], Image.BILINEAR),
                           dtype=np.float32)
        return g

    def shift(self, cur: np.ndarray) -> Shift:
        """Desplazamiento de la escena entre la referencia y `cur` (correlación de fase)."""
        f = np.fft.rfft2(self._prep(cur))
        cross = f * np.conj(self._ref_f)
        cross /= np.abs(cross) + 1e-6
        r = np.fft.irfft2(cross, s=cur.shape)
        h, w = r.shape
        y, x = np.unravel_index(int(np.argmax(r)), r.shape)
        top = float(r[y, x])
        # Un pico en 0 puede ser solo el personaje (en tercera persona no se mueve con la cámara)
        # o restos del HUD: si hay otro pico casi igual de fuerte lejos de 0, ese es el fondo.
        dist_y = np.minimum(np.arange(h), h - np.arange(h))[:, None]
        dist_x = np.minimum(np.arange(w), w - np.arange(w))[None, :]
        if dist_y[y, 0] <= 2 and dist_x[0, x] <= 2:
            masked = np.where((dist_y <= 2) & (dist_x <= 2), -1.0, r)
            y2, x2 = np.unravel_index(int(np.argmax(masked)), r.shape)
            if masked[y2, x2] >= 0.6 * top:
                y, x, top = int(y2), int(x2), float(masked[y2, x2])
        sy, sx = _subpixel(r, int(y), int(x))
        if sy > h / 2:
            sy -= h
        if sx > w / 2:
            sx -= w
        return Shift(float(sx), float(sy), top)

    def score(self, cur: np.ndarray) -> float:
        """Parecido con la referencia (correlación normalizada ponderada, de -1 a 1)."""
        a = self._ref_p
        b = self._prep(cur)
        den = float(np.sqrt((a * a).sum() * (b * b).sum()))
        return float((a * b).sum() / den) if den > 1e-6 else 0.0


def threshold_from_frames(vision: Vision, still_frames: list[np.ndarray]) -> float:
    """Umbral de «ya estoy en el inicio»: lo que se parecían las primeras imágenes de la
    grabación (aún sin moverse) a la captura de inicio, con un margen."""
    if not still_frames:
        return DEFAULT_THRESHOLD
    same = float(np.median([vision.score(f) for f in still_frames]))
    return float(min(0.92, max(0.55, same - 0.08)))


@dataclass
class Calibration:
    """Píxeles (a WIDTH de ancho) que se mueve la escena por cada cuenta de ratón."""
    kx: float | None = None
    ky: float | None = None

    def as_dict(self) -> dict:
        return {"kx": self.kx, "ky": self.ky}

    @classmethod
    def from_dict(cls, d: dict | None) -> "Calibration":
        d = d or {}

        def ok(v):
            return float(v) if isinstance(v, (int, float)) and 1e-5 < abs(v) < 5 else None

        return cls(ok(d.get("kx")), ok(d.get("ky")))


@dataclass
class CameraResult:
    ok: bool          # la cámara quedó alineada
    lost: bool        # no había nada en común (giro enorme): hace falta la IA
    iterations: int
    score: float
    shift: Shift


class CameraServo:
    """Bucle cerrado rápido: medir desplazamiento → girar lo justo → repetir.

    `grab()` devuelve la captura actual (imagen de Pillow o JPEG); `look(dx, dy)` gira la
    cámara en cuentas de ratón; `settle()` espera a que el juego pinte el giro.
    """

    TOLERANCE = 0.75     # px a WIDTH de ancho (≈3 px a 1280)
    MAX_ITER = 12
    PROBE = 60           # cuentas del primer giro de prueba
    MAX_COUNTS = 4000    # tope por corrección

    def __init__(self, vision: Vision, calib: Calibration, grab: Callable[[], object],
                 look: Callable[[int, int], None], settle: Callable[[], None]):
        self.vision = vision
        self.calib = calib
        self._grab = grab
        self._look = look
        self._settle = settle
        self.calibrated = False   # se midió algo nuevo que conviene guardar

    def measure(self) -> tuple[np.ndarray, Shift]:
        g = self.vision.gray(self._grab())
        return g, self.vision.shift(g)

    def _probe(self, axis: str, before: Shift) -> float | None:
        counts = self.PROBE
        for _ in range(3):
            self._look(counts if axis == "x" else 0, counts if axis == "y" else 0)
            self._settle()
            _, after = self.measure()
            moved = (after.dx - before.dx) if axis == "x" else (after.dy - before.dy)
            if after.lost:
                self._look(-counts if axis == "x" else 0, -counts if axis == "y" else 0)
                self._settle()
                return None
            if abs(moved) >= 1.5:
                self.calibrated = True
                return moved / counts
            before = after
            counts *= 3
        return None

    def align(self) -> CameraResult:
        g, s = self.measure()
        it = 0
        y_stuck = False
        while it < self.MAX_ITER:
            if s.lost:
                return CameraResult(False, True, it, self.vision.score(g), s)
            need_x = abs(s.dx) > self.TOLERANCE
            need_y = abs(s.dy) > self.TOLERANCE and not y_stuck
            if not need_x and not need_y:
                return CameraResult(True, False, it, self.vision.score(g), s)
            it += 1
            if need_x and self.calib.kx is None:
                self.calib.kx = self._probe("x", s)
                if self.calib.kx is None:
                    return CameraResult(False, True, it, self.vision.score(g), s)
                g, s = self.measure()
                continue
            if need_y and self.calib.ky is None:
                self.calib.ky = self._probe("y", s)
                if self.calib.ky is None:
                    y_stuck = True  # sin giro vertical medible (o el juego lo limita): solo horizontal
                g, s = self.measure()
                continue
            cx = -s.dx / self.calib.kx if need_x and self.calib.kx else 0.0
            cy = -s.dy / self.calib.ky if need_y and self.calib.ky else 0.0
            cx = int(round(max(-self.MAX_COUNTS, min(self.MAX_COUNTS, cx))))
            cy = int(round(max(-self.MAX_COUNTS, min(self.MAX_COUNTS, cy))))
            if cx == 0 and cy == 0:
                return CameraResult(True, False, it, self.vision.score(g), s)
            prev = s
            self._look(cx, cy)
            self._settle()
            g, s = self.measure()
            # Ajuste fino de la calibración con lo que de verdad se movió.
            if cx and not s.lost:
                k = (s.dx - prev.dx) / cx
                if self.calib.kx and k * self.calib.kx > 0 and 0.3 < k / self.calib.kx < 3:
                    self.calib.kx = 0.5 * self.calib.kx + 0.5 * k
                    self.calibrated = True
            if cy and not s.lost:
                if abs(s.dy - prev.dy) < 0.3:
                    y_stuck = True  # el juego ya no deja mirar más arriba o abajo
                else:
                    k = (s.dy - prev.dy) / cy
                    if self.calib.ky and k * self.calib.ky > 0 and 0.3 < k / self.calib.ky < 3:
                        self.calib.ky = 0.5 * self.calib.ky + 0.5 * k
                        self.calibrated = True
        return CameraResult(abs(s.dx) <= self.TOLERANCE * 2, s.lost, it, self.vision.score(g), s)
