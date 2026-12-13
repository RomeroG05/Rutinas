import { Circle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { AppSettings, Monitor, RecordMode } from "../types";

const MONITOR_KEY = "rutinas.recordMonitor";

function savedMonitor(count: number): number | null {
  const v = localStorage.getItem(MONITOR_KEY);
  const n = v === null || v === "all" ? null : Number(v);
  return n !== null && Number.isInteger(n) && n >= 0 && n < count ? n : null;
}

export function RecordDialog({
  open,
  defaultName,
  settings,
  monitors,
  onCancel,
  onStart,
}: {
  open: boolean;
  defaultName: string;
  settings: Pick<AppSettings, "labels" | "countdown" | "sounds" | "record_mode">;
  monitors: Monitor[];
  onCancel: () => void;
  onStart: (name: string, monitor: number | null, mode: RecordMode) => Promise<void>;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [name, setName] = useState(defaultName);
  const [monitor, setMonitor] = useState<number | null>(null);
  const [mode, setMode] = useState<RecordMode>("normal");
  const multi = monitors.length > 1;
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      setName(defaultName);
      setMonitor(savedMonitor(monitors.length));
      setMode(settings.record_mode);
      setStarting(false);
      d.showModal();
    } else if (!open && d.open) {
      d.close();
    }
  }, [open, defaultName, monitors.length, settings.record_mode]);

  const pick = (m: number | null) => {
    setMonitor(m);
    localStorage.setItem(MONITOR_KEY, m === null ? "all" : String(m));
  };

  const stop = settings.labels.stop_record_key;
  const start = settings.labels.start_record_key;

  return (
    <dialog ref={ref} className="sheet" onCancel={onCancel} aria-labelledby="rec-title">
      <form
        method="dialog"
        onSubmit={async (e) => {
          e.preventDefault();
          setStarting(true);
          await onStart(name.trim() || defaultName, multi && mode === "normal" ? monitor : null, mode);
          setStarting(false);
        }}
      >
        <div className="sheet-body">
          <h2 id="rec-title">Grabar una rutina nueva</h2>
          <div className="field">
            <label htmlFor="rec-name">Nombre</label>
            <input
              id="rec-name"
              className="input"
              value={name}
              maxLength={120}
              onChange={(e) => setName(e.target.value)}
              autoFocus
              onFocus={(e) => e.currentTarget.select()}
            />
          </div>
          <div className="field">
            <span className="field-label" id="rec-mode">
              Qué vas a grabar
            </span>
            <div className="segmented" role="group" aria-labelledby="rec-mode">
              {(
                [
                  ["normal", "Programas y webs"],
                  ["cursor", "Juegos con cursor"],
                  ["game", "Juegos con cursor bloqueado"],
                ] as const
              ).map(([v, l]) => (
                <button
                  key={v}
                  type="button"
                  aria-pressed={mode === v}
                  onClick={() => setMode(v)}
                >
                  {l}
                </button>
              ))}
            </div>
            <span className="hint">
              {mode === "normal"
                ? "Convierte lo que haces en pasos fáciles de editar: clics, textos y atajos, adaptados a tus pantallas."
                : mode === "cursor"
                  ? "Guarda la posición de cada clic y la duración de las pulsaciones. Mantén el botón derecho para grabar un giro de cámara."
                  : "Para juegos con cursor bloqueado. Graba los giros de cámara y la duración de cada pulsación."}
            </span>
          </div>
          {multi && mode === "normal" && (
            <div className="field">
              <span className="field-label" id="rec-mon">
                Grabar en
              </span>
              <div className="segmented" role="group" aria-labelledby="rec-mon">
                <button type="button" aria-pressed={monitor === null} onClick={() => pick(null)}>
                  Todas las pantallas
                </button>
                {monitors.map((m) => (
                  <button key={m.index} type="button" aria-pressed={monitor === m.index} onClick={() => pick(m.index)}>
                    Pantalla {m.index + 1}
                    {m.primary ? " (principal)" : ""}
                  </button>
                ))}
              </div>
              <span className="hint">
                {monitor === null
                  ? "Se graba lo que hagas en cualquier pantalla."
                  : `Solo se graba lo que hagas en la pantalla ${monitor + 1}; los clics en otras pantallas, y lo que escribas después de ellos, se ignoran. Al reproducir, solo se usará esa pantalla.`}
              </span>
            </div>
          )}
          <div className="steps-explain">
            <div>
              <b>1</b>
              <span>Tendrás {settings.countdown} segundos para ir a la ventana donde empieza tu rutina.</span>
            </div>
            <div>
              <b>2</b>
              <span>Haz lo que quieras repetir: clics, escribir, atajos, abrir programas…</span>
            </div>
            <div>
              <b>3</b>
              <span>
                Pulsa <kbd>{stop}</kbd> en cualquier momento para terminar. La rutina se guarda sola.
                {settings.sounds && " Oirás un aviso al empezar y otro al terminar."}
              </span>
            </div>
          </div>
          {start && (
            <p className="hint">
              La próxima vez puedes empezar sin abrir esta ventana: pulsa <kbd>{start}</kbd> en cualquier programa.
            </p>
          )}
        </div>
        <div className="sheet-actions">
          <button type="button" className="btn btn-ghost" onClick={onCancel}>
            Cancelar
          </button>
          <button type="submit" className="btn btn-rust" disabled={starting}>
            <Circle size={13} fill="currentColor" aria-hidden="true" />
            {starting ? "Preparando…" : "Empezar a grabar"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
