import { Square } from "lucide-react";
import { useEffect, useState } from "react";
import type { EngineStatus } from "../types";

export function PlayBar({ status, stopKey, onStop }: { status: EngineStatus; stopKey: string; onStop: () => void }) {
  const p = status.play;
  const [, tick] = useState(0);
  useEffect(() => {
    const id = window.setInterval(() => tick((n) => n + 1), 250);
    return () => clearInterval(id);
  }, []);
  if (!p) return null;

  const repeat = p.options.repeat;
  const iteration = p.iteration ?? 1;
  const total = p.step_total ?? 0;
  const idx = (p.step_index ?? -1) + 1;
  let fraction = 0;
  if (status.state === "playing" && p.iteration_length > 0 && p.step_offset !== undefined && p.step_started) {
    const within = p.step_offset + (p.phase === "click_check" ? 0 : Date.now() / 1000 - p.step_started);
    fraction = Math.min(within / p.iteration_length, 1);
  }
  const key = stopKey;

  return (
    <div className="playbar" role="status" aria-live="polite">
      <div>
        <strong>
          {status.state === "countdown" ? `«${p.routine_name}» empieza en ${Math.ceil(status.countdown)}…` : `Reproduciendo «${p.routine_name}»`}
        </strong>
        <div className="meta">
          {status.state === "countdown"
            ? "Cambia a la ventana donde debe empezar la rutina."
            : p.phase === "pause"
              ? `Pausa antes de la vuelta ${iteration}`
              : p.phase === "realign" && p.realign
                ? p.realign.attempt > 0 && p.realign.state !== "aligned"
                  ? `Volviendo al punto de inicio con ${p.realign.provider} · intento ${p.realign.attempt} de ${p.realign.max} · ${p.realign.message}`
                  : `Volviendo al punto de inicio · ${p.realign.message}`
                : p.phase === "click_check"
                  ? `Buscando el control del paso ${idx} con IA…`
                  : `Vuelta ${iteration}${repeat === 0 ? " · sin fin" : ` de ${repeat}`} · paso ${idx} de ${total}`}
        </div>
      </div>
      <div className="progress" aria-hidden="true">
        <i style={{ width: `${fraction * 100}%` }} />
      </div>
      <button className="btn" onClick={onStop}>
        <Square size={14} fill="currentColor" aria-hidden="true" />
        Detener <kbd>{key}</kbd>
      </button>
    </div>
  );
}
