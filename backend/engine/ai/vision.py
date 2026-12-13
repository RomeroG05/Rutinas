"""Visión local, sin IA: alinea la cámara en milisegundos y dice si ya se está en el inicio.

Por qué: preguntar a un modelo cuesta segundos por intento y los modelos no saben
cuántas «cuentas» del ratón equivalen a un píxel. El giro de cámara es un problema
geométrico que se resuelve en local:

- **Correlación de fase** (FFT): mide cuánto se ha desplazado la imagen actual respecto
  a la del punto de inicio, con precisión de décimas de píxel, en ~10 ms.
- **Varias escalas**: si el personaje no está exactamente en el mismo sitio, la escena se
  ve algo más cerca o más lejos y la correlación directa falla (con un 5 % ya mide giros
  falsos). Entonces se prueba acercando la imagen actual o la de inicio y se queda con la
  escala más clara: el giro sale bien aunque la posición no sea idéntica.
- **Confianza (PSR)**: pico frente al ruido de la correlación. Por debajo de `MIN_PSR` la
  medida no es fiable y no se gira a ciegas.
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
MIN_PSR = 10.0         # confianza mínima de la medida (pico frente al ruido)
SURE_PSR = 60.0        # con esta confianza a escala 1 no hace falta probar otras escalas
SCALES = (1.05, 1.1, 1.17, 1.25)  # acercamientos probados (a la imagen actual y a la de inicio)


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
    peak: float    # confianza (PSR); < MIN_PSR = la medida no es fiable
    scale: float = 1.0  # >1: la escena se ve más cerca que al empezar (el personaje avanzó)

    @property
    def lost(self) -> bool:
        return self.peak < MIN_PSR


def _zoom_in(g: np.ndarray, z: float) -> np.ndarray:
    """Acerca la imagen `z` veces respecto a su centro (mismo tamaño)."""
    h, w = g.shape
    cw, ch = w / z, h / z
    im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
    im = im.crop(((w - cw) / 2, (h - ch) / 2, (w + cw) / 2, (h + ch) / 2)).resize((w, h), Image.BILINEAR)
    return np.asarray(im, dtype=np.float32)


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
        # La de inicio acercada, para cuando el personaje quedó más lejos que al empezar.
        self._ref_zoom = {z: np.fft.rfft2(self._prep(_zoom_in(self.ref, z))) for z in SCALES}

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

    def _correlate(self, ref_f: np.ndarray, cur: np.ndarray) -> tuple[float, float, float]:
        """Correlación de fase: (dx, dy, PSR)."""
        f = np.fft.rfft2(self._prep(cur))
        cross = f * np.conj(ref_f)
        cross /= np.abs(cross) + 1e-6
        r = np.fft.irfft2(cross, s=cur.shape)
        h, w = r.shape
        dist_y = np.minimum(np.arange(h), h - np.arange(h))[:, None]
        dist_x = np.minimum(np.arange(w), w - np.arange(w))[None, :]
        y, x = np.unravel_index(int(np.argmax(r)), r.shape)
        top = float(r[y, x])
        # Un pico en 0 puede ser solo el personaje (en tercera persona no se mueve con la cámara)
        # o restos del HUD: si hay otro pico casi igual de fuerte lejos de 0, ese es el fondo.
        if dist_y[y, 0] <= 2 and dist_x[0, x] <= 2:
            masked = np.where((dist_y <= 2) & (dist_x <= 2), -1.0, r)
            y2, x2 = np.unravel_index(int(np.argmax(masked)), r.shape)
            if masked[y2, x2] >= 0.6 * top:
                y, x, top = int(y2), int(x2), float(masked[y2, x2])
        near = (np.minimum(np.abs(np.arange(h) - y), h - np.abs(np.arange(h) - y))[:, None] <= 3) & \
               (np.minimum(np.abs(np.arange(w) - x), w - np.abs(np.arange(w) - x))[None, :] <= 3)
        rest = r[~near]
        psr = (top - float(rest.mean())) / (float(rest.std()) + 1e-9)
        sy, sx = _subpixel(r, int(y), int(x))
        if sy > h / 2:
            sy -= h
        if sx > w / 2:
            sx -= w
        return float(sx), float(sy), float(psr)

    def shift(self, cur: np.ndarray) -> Shift:
        """Desplazamiento de la escena entre la referencia y `cur`, a la escala más clara."""
        dx, dy, psr = self._correlate(self._ref_f, cur)
        best = Shift(dx, dy, psr, 1.0)
        if psr >= SURE_PSR:
            return best
        for z in SCALES:
            # Imagen actual acercada: el personaje quedó más lejos que al empezar.
            dx, dy, psr = self._correlate(self._ref_f, _zoom_in(cur, z))
            if psr > best.peak:
                best = Shift(dx / z, dy / z, psr, 1 / z)
            # Imagen de inicio acercada: el personaje quedó más cerca.
            dx, dy, psr = self._correlate(self._ref_zoom[z], cur)
            if psr > best.peak:
                best = Shift(dx, dy, psr, z)
        return best

    def score(self, cur: np.ndarray, scale: float = 1.0) -> float:
        """Parecido con la referencia (correlación normalizada ponderada, de -1 a 1).
        Con `scale` (la de `shift`) se compara a la misma escala: si el personaje está algo
        más cerca o más lejos, una cámara bien girada sigue pareciéndose."""
        if scale > 1.001:
            a, b = self._prep(_zoom_in(self.ref, scale)), self._prep(cur)
        elif scale < 0.999:
            a, b = self._ref_p, self._prep(_zoom_in(cur, 1 / scale))
        else:
            a, b = self._ref_p, self._prep(cur)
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
    score: float      # parecido a la escala medida (¿la cámara está bien girada?)
    shift: Shift
    here: float = 0.0  # parecido sin corregir escala (¿estamos en el mismo sitio?)

    def at_origin(self, threshold: float) -> bool:
        return self.ok and abs(self.shift.scale - 1) < 0.03 and self.here >= threshold


class CameraServo:
    """Bucle cerrado rápido: medir desplazamiento → girar lo justo → repetir.

    Primero el giro horizontal y, con ese ya bien, el vertical (solo si la medida es clara:
    muchos juegos limitan mirar arriba y abajo). Nunca deja la cámara peor de como la
    encontró a ciegas: los giros de prueba que no sirven se deshacen, si una corrección no
    acerca se para, y al final se exige que la escena se parezca de verdad a la del inicio.

    `grab()` devuelve la captura actual (imagen de Pillow o JPEG); `look(dx, dy)` gira la
    cámara en cuentas de ratón; `settle()` espera a que el juego pinte el giro.
    """

    TOLERANCE = 0.75     # px a WIDTH de ancho (≈4 px a 1920)
    MAX_ITER = 10
    PROBE = 60           # cuentas del primer giro de prueba
    MAX_COUNTS = 4000    # tope por corrección
    MIN_Y = 2.0          # px: por debajo, el giro vertical no merece la pena
    SURE_Y_PSR = 20.0    # confianza mínima para tocar el giro vertical

    def __init__(self, vision: Vision, calib: Calibration, grab: Callable[[], object],
                 look: Callable[[int, int], None], settle: Callable[[], None]):
        self.vision = vision
        self.calib = calib
        self._grab = grab
        self._look = look
        self._settle = settle
        self.calibrated = False   # se midió algo nuevo que conviene guardar

    @property
    def min_score(self) -> float:
        """Parecido mínimo para fiarse de una alineación (con la cámara bien, aunque el
        personaje esté algo desplazado, la escena se parece mucho más que esto)."""
        return max(0.25, self.vision.threshold - 0.4)

    def measure(self) -> tuple[np.ndarray, Shift]:
        g = self.vision.gray(self._grab())
        return g, self.vision.shift(g)

    def _move(self, cx: int, cy: int) -> tuple[np.ndarray, Shift]:
        self._look(cx, cy)
        self._settle()
        return self.measure()

    def _probe(self, axis: str, before: Shift) -> float | None:
        """Gira un poco para medir cuántos píxeles mueve cada cuenta. Si no se ve efecto,
        deshace todo lo girado: nunca deja la cámara desviada."""
        counts, total = self.PROBE, 0
        for _ in range(3 if axis == "x" else 2):
            dx, dy = (counts, 0) if axis == "x" else (0, counts)
            _, after = self._move(dx, dy)
            total += counts
            moved = (after.dx - before.dx) if axis == "x" else (after.dy - before.dy)
            if not after.lost and abs(moved) >= 1.5:
                self.calibrated = True
                return moved / total
            counts *= 3
        self._move(-total if axis == "x" else 0, -total if axis == "y" else 0)
        return None

    def _result(self, ok: bool, lost: bool, it: int, g: np.ndarray, s: Shift) -> CameraResult:
        score = self.vision.score(g, s.scale)
        if ok and score < self.min_score:
            ok, lost = False, True  # cuadra el giro pero no la escena: medida engañosa
        here = score if abs(s.scale - 1) < 1e-3 else self.vision.score(g)
        return CameraResult(ok, lost, it, score, s, here)

    def _axis(self, axis: str, g: np.ndarray, s: Shift, it: int) -> tuple[np.ndarray, Shift, int, bool]:
        """Corrige un eje. Devuelve (imagen, medida, iteraciones, ok)."""
        strikes = 0
        while it < self.MAX_ITER:
            if s.lost:
                return g, s, it, False
            err = s.dx if axis == "x" else s.dy
            if abs(err) <= self.TOLERANCE:
                return g, s, it, True
            it += 1
            k = self.calib.kx if axis == "x" else self.calib.ky
            if k is None:
                k = self._probe(axis, s)
                if axis == "x":
                    self.calib.kx = k
                else:
                    self.calib.ky = k
                if k is None:
                    return g, s, it, False
                g, s = self.measure()
                continue
            c = int(round(max(-self.MAX_COUNTS, min(self.MAX_COUNTS, -err / k))))
            if c == 0:
                return g, s, it, True
            prev = err
            g, s = self._move(c, 0) if axis == "x" else self._move(0, c)
            if s.lost:
                return g, s, it, False
            new = s.dx if axis == "x" else s.dy
            if abs(new) > 0.7 * abs(prev) and abs(prev) > 2 * self.TOLERANCE:
                strikes += 1  # la corrección no acercó: la medida o la calibración fallan
                if strikes >= 2:
                    return g, s, it, False
            else:
                # Ajuste fino de la calibración con lo que de verdad se movió.
                real = (new - prev) / c
                if real * k > 0 and 0.3 < real / k < 3:
                    k = 0.5 * k + 0.5 * real
                    if axis == "x":
                        self.calib.kx = k
                    else:
                        self.calib.ky = k
                    self.calibrated = True
        err = s.dx if axis == "x" else s.dy
        return g, s, it, abs(err) <= 2 * self.TOLERANCE

    def align(self) -> CameraResult:
        g, s = self.measure()
        g, s, it, ok_x = self._axis("x", g, s, 0)
        if not ok_x:
            return self._result(False, s.lost or True, it, g, s)
        # Vertical solo si hay un error claro y una medida segura.
        if abs(s.dy) > max(self.MIN_Y, self.TOLERANCE) and s.peak >= self.SURE_Y_PSR:
            g2, s2, it, ok_y = self._axis("y", g, s, it)
            if ok_y or not s2.lost:
                g, s = g2, s2
        return self._result(True, False, it, g, s)
