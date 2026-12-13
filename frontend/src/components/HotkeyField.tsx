import { Keyboard } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { api } from "../api";
import { hotkeyFromEvent, hotkeyLabel } from "../hotkeys";

/** Elige un atajo pulsándolo: una tecla (F8) o una combinación (Ctrl + Mayús + R). */
export function HotkeyField({
  label,
  hint,
  value,
  disabled,
  optional = false,
  onSave,
}: {
  label: string;
  hint: string;
  value: string;
  disabled?: boolean;
  optional?: boolean;
  onSave: (spec: string) => void;
}) {
  const id = useId();
  const [listening, setListening] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    if (!listening) return;
    // Mientras eliges, el atajo global no debe ponerse a grabar.
    api.pauseHotkeys(60).catch(() => {});
    const onKey = (e: KeyboardEvent) => {
      e.preventDefault();
      e.stopPropagation();
      if (e.key === "Escape" && !e.ctrlKey && !e.altKey && !e.metaKey) {
        setListening(false);
        return;
      }
      const spec = hotkeyFromEvent(e);
      if (spec === null) return; // solo modificadores: esperar a la tecla principal
      if (spec === "") {
        setProblem("Esa tecla no se puede usar. Prueba con F1–F12, o con Ctrl/Alt + una letra o un número.");
        return;
      }
      setProblem(null);
      setListening(false);
      if (spec !== value) onSave(spec);
    };
    const stop = () => setListening(false);
    window.addEventListener("keydown", onKey, true);
    window.addEventListener("blur", stop);
    return () => {
      window.removeEventListener("keydown", onKey, true);
      window.removeEventListener("blur", stop);
      api.pauseHotkeys(0).catch(() => {});
    };
  }, [listening, value, onSave]);

  return (
    <div className="field">
      <span className="field-label" id={`${id}l`}>
        {label}
      </span>
      <div className="hotkey-row">
        <button
          type="button"
          className="hotkey-capture"
          data-listening={listening}
          aria-labelledby={`${id}l ${id}v`}
          aria-describedby={`${id}h`}
          disabled={disabled}
          onClick={() => {
            setProblem(null);
            setListening((l) => !l);
          }}
        >
          <Keyboard size={16} aria-hidden="true" />
          <span id={`${id}v`} aria-live="polite">
            {listening ? "Pulsa la tecla o combinación…" : value ? <kbd>{hotkeyLabel(value)}</kbd> : "Sin atajo"}
          </span>
        </button>
        {listening ? (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setListening(false)}>
            Cancelar
          </button>
        ) : (
          <>
            <button type="button" className="btn btn-ghost btn-sm" disabled={disabled} onClick={() => setListening(true)}>
              Cambiar
            </button>
            {optional && value && (
              <button type="button" className="btn btn-ghost btn-sm" disabled={disabled} onClick={() => onSave("")}>
                Quitar
              </button>
            )}
          </>
        )}
      </div>
      <span className="hint" id={`${id}h`}>
        {problem ?? hint}
      </span>
    </div>
  );
}
