import { useId, useState } from "react";
import { BUTTON_LABEL, SPECIAL_KEYS, isWindows, keyFromBrowser, keyLabel } from "../steps";
import type { KeyDef, Step } from "../types";

function NumberField({
  label,
  value,
  onChange,
  min = 0,
  max = 86400,
  step = 0.1,
  suffix,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  min?: number;
  max?: number;
  step?: number;
  suffix?: string;
}) {
  const id = useId();
  const [text, setText] = useState(String(value));
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <span className="inline-field">
        <input
          id={id}
          className="input input-num num"
          type="number"
          inputMode="decimal"
          min={min}
          max={max}
          step={step}
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            const v = parseFloat(e.target.value.replace(",", "."));
            if (!isNaN(v)) onChange(Math.min(Math.max(v, min), max));
          }}
          onBlur={() => setText(String(value))}
        />
        {suffix && <span className="hint">{suffix}</span>}
      </span>
    </div>
  );
}

function HotkeyCapture({ keys, onChange }: { keys: KeyDef[]; onChange: (k: KeyDef[]) => void }) {
  const id = useId();
  const [listening, setListening] = useState(false);
  return (
    <div className="field">
      <label htmlFor={id}>Combinación</label>
      <input
        id={id}
        className="input"
        readOnly
        value={listening ? "Pulsa la combinación ahora…" : keys.map(keyLabel).join(" + ")}
        onFocus={() => setListening(true)}
        onBlur={() => setListening(false)}
        onKeyDown={(e) => {
          if (e.key === "Tab") return;
          e.preventDefault();
          const main = keyFromBrowser(e);
          if (!main) return;
          const mods: KeyDef[] = [];
          if (e.ctrlKey) mods.push({ name: "ctrl" });
          if (e.altKey) mods.push({ name: "alt" });
          if (e.shiftKey) mods.push({ name: "shift" });
          if (e.metaKey) mods.push({ name: "cmd" });
          onChange([...mods, main]);
          e.currentTarget.blur();
        }}
        style={{ cursor: "pointer", maxWidth: 320 }}
      />
      <span className="hint">
        Haz clic en el campo y pulsa la combinación (por ejemplo Ctrl + T). Algunas, como Alt + Tab o la tecla{" "}
        {isWindows() ? "Windows" : "Super"}, el sistema no deja capturarlas aquí: grábalas en una rutina.
      </span>
    </div>
  );
}

export function StepEditor({ step, onChange }: { step: Step; onChange: (s: Step) => void }) {
  const set = (patch: Partial<Step>) => onChange({ ...step, ...patch } as Step);
  const uid = useId();

  const delay = (
    <NumberField
      label="Espera antes de este paso"
      value={step.delay}
      onChange={(v) => set({ delay: v })}
      max={3600}
      suffix="segundos"
    />
  );

  switch (step.type) {
    case "text":
      return (
        <div className="step-edit">
          <div className="field">
            <label htmlFor={uid}>Texto que se escribirá</label>
            <textarea
              id={uid}
              className="textarea"
              value={step.text}
              onChange={(e) => onChange({ ...step, text: e.target.value, chars: null })}
              placeholder="Por ejemplo: música para estudiar"
            />
            {step.chars ? (
              <span className="hint">Se repetirán exactamente las teclas que grabaste. Si cambias el texto, se escribirá el texto nuevo.</span>
            ) : (
              <span className="hint">Se escribe donde esté el cursor en ese momento.</span>
            )}
          </div>
          <div className="row">{delay}</div>
        </div>
      );
    case "key":
      return (
        <div className="step-edit">
          <div className="row">
            <div className="field">
              <label htmlFor={uid}>Tecla</label>
              <select
                id={uid}
                className="select"
                value={step.key.name ?? "__current"}
                onChange={(e) => set({ key: { name: e.target.value } })}
                style={{ minWidth: 200 }}
              >
                {!step.key.name || !SPECIAL_KEYS.includes(step.key.name) ? (
                  <option value={step.key.name ?? "__current"}>{keyLabel(step.key)}</option>
                ) : null}
                {SPECIAL_KEYS.map((k) => (
                  <option key={k} value={k}>
                    {keyLabel({ name: k })}
                  </option>
                ))}
              </select>
            </div>
            <NumberField label="Veces" value={step.times} onChange={(v) => set({ times: Math.round(v) })} min={1} max={500} step={1} />
            {delay}
          </div>
        </div>
      );
    case "hotkey":
      return (
        <div className="step-edit">
          <HotkeyCapture keys={step.keys} onChange={(keys) => set({ keys })} />
          <div className="row">
            <NumberField label="Veces" value={step.times} onChange={(v) => set({ times: Math.round(v) })} min={1} max={500} step={1} />
            {delay}
          </div>
        </div>
      );
    case "wait":
      return (
        <div className="step-edit">
          <div className="row">
            <NumberField label="Duración de la espera" value={step.seconds} onChange={(v) => set({ seconds: v })} suffix="segundos" />
            {delay}
          </div>
          <span className="hint">Las esperas añadidas a mano duran lo mismo aunque reproduzcas la rutina más rápido.</span>
        </div>
      );
    case "open_url":
      return (
        <div className="step-edit">
          <div className="field">
            <label htmlFor={uid}>Dirección web</label>
            <input
              id={uid}
              className="input"
              value={step.url}
              onChange={(e) => set({ url: e.target.value })}
              placeholder="https://www.youtube.com"
              inputMode="url"
            />
            <span className="hint">Se abre en tu navegador predeterminado, en una pestaña nueva.</span>
          </div>
          <div className="row">{delay}</div>
        </div>
      );
    case "launch":
      return (
        <div className="step-edit">
          <div className="field">
            <label htmlFor={uid}>Programa</label>
            <input id={uid} className="input" value={step.command} onChange={(e) => set({ command: e.target.value })} />
            <span className="hint">
              {isWindows()
                ? "Escribe su nombre (notepad, chrome, msedge, calc, spotify) o pega la ruta completa del programa."
                : "Escribe la orden del programa (firefox, google-chrome, nautilus, gnome-terminal, xed) o la ruta de un archivo."}
            </span>
          </div>
          <div className="row">{delay}</div>
        </div>
      );
    case "click":
      return (
        <div className="step-edit">
          <div className="row">
            <div className="field">
              <label htmlFor={uid}>Botón</label>
              <select id={uid} className="select" value={step.button} onChange={(e) => set({ button: e.target.value as typeof step.button })}>
                {(Object.keys(BUTTON_LABEL) as (keyof typeof BUTTON_LABEL)[]).map((b) => (
                  <option key={b} value={b}>
                    {BUTTON_LABEL[b][0].toUpperCase() + BUTTON_LABEL[b].slice(1)}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor={`${uid}c`}>Tipo</label>
              <select id={`${uid}c`} className="select" value={step.count} onChange={(e) => set({ count: Number(e.target.value) })}>
                <option value={1}>Clic</option>
                <option value={2}>Doble clic</option>
                <option value={3}>Triple clic</option>
              </select>
            </div>
            {delay}
          </div>
          <span className="hint num">
            Posición grabada: monitor {step.pos.m + 1}, a {Math.round(step.pos.rx * 100)} % del ancho y {Math.round(step.pos.ry * 100)} % del alto.
          </span>
        </div>
      );
    case "scroll":
      return (
        <div className="step-edit">
          <div className="row">
            <NumberField
              label="Pasos de rueda (negativo = abajo)"
              value={step.dy}
              onChange={(v) => set({ dy: Math.round(v) })}
              min={-500}
              max={500}
              step={1}
            />
            {delay}
          </div>
        </div>
      );
    case "key_down":
    case "mouse_down":
    case "key_up":
    case "mouse_up":
    case "wheel":
    case "look":
      return (
        <div className="step-edit">
          <div className="row">{delay}</div>
          <span className="hint">
            {step.type === "key_down" || step.type === "mouse_down"
              ? "Para mantenerla más o menos tiempo, cambia la espera del paso «Soltar» que le corresponde."
              : step.type === "key_up" || step.type === "mouse_up"
                ? "La espera de este paso es cuánto se mantiene pulsada desde el paso anterior."
                : step.type === "look"
                  ? "El movimiento de cámara se reproduce tal cual, con su misma velocidad."
                  : "Se reproduce en el momento exacto en que se grabó."}
          </span>
        </div>
      );
    default:
      return (
        <div className="step-edit">
          <div className="row">{delay}</div>
          <span className="hint">El recorrido grabado del ratón se reproduce tal cual, adaptado a tus pantallas.</span>
        </div>
      );
  }
}
