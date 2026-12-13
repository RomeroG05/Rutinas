import { Scissors } from "lucide-react";
import { useId } from "react";
import { clock } from "../format";
import { placeSteps, stepTitle } from "../steps";
import type { Step } from "../types";

export type Trim = { start: number; end: number }; // índices (incluidos) de los pasos que se conservan

/** Momento del rollo en que empieza el paso i (antes de su espera). */
export function boundary(steps: Step[], speed: number, i: number): number {
  const { placed, total } = placeSteps(steps, speed);
  if (i >= placed.length) return total;
  return placed[i].start - (placed[i].step.delay || 0) / speed;
}

/** Aplica el recorte. El primer paso conservado no espera más de 1 s al empezar. */
export function applyTrim(steps: Step[], t: Trim): Step[] {
  const kept = steps.slice(t.start, t.end + 1);
  if (t.start > 0 && kept.length) kept[0] = { ...kept[0], delay: Math.min(kept[0].delay || 0, 1) };
  return kept;
}

export function TrimBar({
  steps,
  speed,
  trim,
  onChange,
  onApply,
  onCancel,
  onHover,
}: {
  steps: Step[];
  speed: number;
  trim: Trim;
  onChange: (t: Trim) => void;
  onApply: () => void;
  onCancel: () => void;
  onHover: (id: string | null) => void;
}) {
  const id = useId();
  const n = steps.length;
  const fromStart = trim.start;
  const fromEnd = n - 1 - trim.end;
  const before = placeSteps(steps, speed).total;
  const after = placeSteps(applyTrim(steps, trim), speed).total;
  const describe = (i: number) => `paso ${i + 1} · ${stepTitle(steps[i])}`;

  let summary = "Mueve los controles para elegir dónde empieza y dónde termina la rutina.";
  if (fromStart || fromEnd) {
    const parts = [];
    if (fromStart) parts.push(`${fromStart} ${fromStart === 1 ? "paso" : "pasos"} del inicio`);
    if (fromEnd) parts.push(`${fromEnd} ${fromEnd === 1 ? "paso" : "pasos"} del final`);
    summary = `Se quitarán ${parts.join(" y ")}. Cada vuelta pasará de ${clock(before)} a ${clock(after)}.`;
  }

  return (
    <section className="trimbar" aria-labelledby={`${id}t`}>
      <h2 id={`${id}t`}>
        <Scissors size={16} aria-hidden="true" />
        Recortar la rutina
      </h2>
      <div className="trim-fields">
        <div className="field">
          <label htmlFor={`${id}s`}>Empieza en</label>
          <input
            id={`${id}s`}
            type="range"
            min={0}
            max={n - 1}
            value={trim.start}
            onChange={(e) => {
              const start = Math.min(Number(e.target.value), trim.end);
              onChange({ ...trim, start });
              onHover(steps[start].id);
            }}
            onPointerUp={() => onHover(null)}
            onBlur={() => onHover(null)}
            aria-valuetext={describe(trim.start)}
          />
          <span className="hint num">
            {describe(trim.start)} · {clock(boundary(steps, speed, trim.start))}
          </span>
        </div>
        <div className="field">
          <label htmlFor={`${id}e`}>Termina en</label>
          <input
            id={`${id}e`}
            type="range"
            min={0}
            max={n - 1}
            value={trim.end}
            onChange={(e) => {
              const end = Math.max(Number(e.target.value), trim.start);
              onChange({ ...trim, end });
              onHover(steps[end].id);
            }}
            onPointerUp={() => onHover(null)}
            onBlur={() => onHover(null)}
            aria-valuetext={describe(trim.end)}
          />
          <span className="hint num">
            {describe(trim.end)} · {clock(boundary(steps, speed, trim.end + 1))}
          </span>
        </div>
      </div>
      <div className="trim-foot">
        <p className="hint" aria-live="polite">
          {summary}
        </p>
        <div className="trim-actions">
          <button className="btn btn-ghost btn-sm" onClick={onCancel}>
            Cancelar
          </button>
          <button className="btn btn-rust btn-sm" onClick={onApply} disabled={!fromStart && !fromEnd}>
            <Scissors size={14} aria-hidden="true" />
            Recortar
          </button>
        </div>
      </div>
    </section>
  );
}
