import { Circle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { keyLabel } from "../steps";
import type { AppSettings } from "../types";

export function RecordDialog({
  open,
  defaultName,
  settings,
  onCancel,
  onStart,
}: {
  open: boolean;
  defaultName: string;
  settings: Pick<AppSettings, "stop_record_key" | "countdown">;
  onCancel: () => void;
  onStart: (name: string) => Promise<void>;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [name, setName] = useState(defaultName);
  const [starting, setStarting] = useState(false);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      setName(defaultName);
      setStarting(false);
      d.showModal();
    } else if (!open && d.open) {
      d.close();
    }
  }, [open, defaultName]);

  const stop = keyLabel({ name: settings.stop_record_key });

  return (
    <dialog ref={ref} className="sheet" onCancel={onCancel} aria-labelledby="rec-title">
      <form
        method="dialog"
        onSubmit={async (e) => {
          e.preventDefault();
          setStarting(true);
          await onStart(name.trim() || defaultName);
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
              </span>
            </div>
          </div>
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
