"""Recupera el cursor libre a partir de las muestras sincronizadas del vídeo."""
from bisect import bisect_left

from .screens import encode_point


def recover_game_cursor(steps: list[dict], screens: list[dict], frames: list) -> list[dict]:
    """Reconstruye posiciones aproximadas. Durante el arrastre derecho conserva el giro grabado."""
    samples = [(row[0], row[3], row[4]) for row in frames if len(row) >= 5]
    if len(samples) < 2:
        raise ValueError("Se necesita el vídeo de la grabación para recuperar el cursor.")
    times = [t for t, _, _ in samples]

    def point(t):
        i = bisect_left(times, t)
        a, x, y = samples[max(0, i - 1)]
        b, u, v = samples[min(i, len(samples) - 1)]
        if min(abs(t - a), abs(t - b)) > 0.5:
            raise ValueError("El vídeo no cubre todos los movimientos del cursor. Graba de nuevo con «Juegos con cursor».")
        progress = (t - a) / (b - a) if a < b else 0
        return encode_point(round(x + progress * (u - x)), round(y + progress * (v - y)), screens)

    recovered = []
    looking = False
    for step in steps:
        kind = step["type"]
        if not looking and kind in ("look", "mouse_down", "mouse_up", "wheel"):
            if "rt" not in step:
                raise ValueError("Los pasos necesitan las marcas de tiempo de la grabación para recuperar el cursor.")
            t = step["rt"]
            if kind == "look":
                path = []
                for p in step["path"]:
                    t += p["dt"]
                    path.append({"dt": p["dt"], "p": point(t)})
                step = {**step, "type": "move", "timed": True, "path": path}
            else:
                step = {**step, "pos": point(t)}
        if step.get("button") == "right" and kind in ("mouse_down", "mouse_up"):
            looking = kind == "mouse_down"
        recovered.append(step)
    return recovered
