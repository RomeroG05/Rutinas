"""Avisos sonoros al empezar y terminar una grabación.

Los sonidos se generan aquí mismo (sin archivos de audio en el repositorio) y se
reproducen sin bloquear: en Windows con winsound; en Linux con el primer
reproductor disponible (paplay, pw-play o aplay).
"""
from __future__ import annotations

import logging
import math
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

from .platform_utils import IS_WINDOWS

log = logging.getLogger("engine")

RATE = 44100
# (frecuencia Hz, duración s) de cada nota
TONES = {
    "start": [(659.25, 0.09), (987.77, 0.16)],   # mi → si: sube, «empieza»
    "stop": [(987.77, 0.09), (659.25, 0.18)],    # si → mi: baja, «termina»
}
_DIR = Path(tempfile.gettempdir()) / "rutinas-sonidos"


def _render(notes: list[tuple[float, float]], volume: float = 0.35) -> bytes:
    frames = bytearray()
    for freq, dur in notes:
        n = int(RATE * dur)
        fade = int(RATE * 0.012)
        for i in range(n):
            env = min(1.0, i / fade, (n - i) / fade)  # sin chasquidos
            # Seno con un poco de segundo armónico: suena a «campanita», no a pitido.
            v = math.sin(2 * math.pi * freq * i / RATE) + 0.25 * math.sin(4 * math.pi * freq * i / RATE)
            frames += struct.pack("<h", int(32767 * volume * env * v / 1.25))
        frames += b"\x00\x00" * int(RATE * 0.015)
    return bytes(frames)


def sound_path(name: str) -> Path:
    path = _DIR / f"{name}.wav"
    if not path.exists():
        _DIR.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(_render(TONES[name]))
        tmp.replace(path)
    return path


def play(name: str) -> None:
    """Reproduce un aviso («start» o «stop») sin esperar a que termine. Nunca lanza errores."""
    try:
        path = sound_path(name)
        if IS_WINDOWS:
            import winsound

            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return
        for cmd in (["paplay"], ["pw-play"], ["aplay", "-q"]):
            if shutil.which(cmd[0]):
                subprocess.Popen(cmd + [str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 stdin=subprocess.DEVNULL, start_new_session=True)
                return
        log.info("No hay reproductor de sonido disponible")
    except Exception as exc:  # pragma: no cover - el sonido nunca debe romper la grabación
        log.warning("No se pudo reproducir el sonido %s: %s", name, exc)
