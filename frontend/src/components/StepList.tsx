import { ArrowDown, ArrowUp, ChevronDown, Plus, Trash2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { seconds } from "../format";
import { STEP_META, holdDurations, isMotion, makeStep, stepDetail, stepTitle, type InsertableType } from "../steps";
import type { Step } from "../types";
import { AddStepMenu } from "./AddStepMenu";
import { StepEditor } from "./StepEditor";

export function StepList({
  steps,
  onChange,
  hover,
  onHover,
  openStep,
  onOpen,
  currentIndex,
  isPlaying,
  trim = null,
}: {
  trim?: { start: number; end: number } | null;
  steps: Step[];
  onChange: (s: Step[]) => void;
  hover: string | null;
  onHover: (id: string | null) => void;
  openStep: string | null;
  onOpen: (id: string | null) => void;
  currentIndex: number;
  isPlaying: boolean;
}) {
  const [showMoves, setShowMoves] = useState(false);
  const listRef = useRef<HTMLOListElement>(null);
  const moveCount = steps.filter(isMotion).length;
  const holds = useMemo(() => holdDurations(steps), [steps]);

  // Al elegir un paso en el rollo o al reproducir, lo trae a la vista.
  const focusId = openStep ?? (currentIndex >= 0 ? steps[currentIndex]?.id : null);
  useEffect(() => {
    if (!focusId) return;
    const s = steps.find((x) => x.id === focusId);
    if (openStep && s && isMotion(s) && !showMoves) setShowMoves(true);
    listRef.current?.querySelector(`[data-id="${focusId}"]`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [focusId, steps, showMoves]);

  const replace = (i: number, s: Step) => onChange(steps.map((x, j) => (j === i ? s : x)));
  const remove = (i: number) => {
    onChange(steps.filter((_, j) => j !== i));
    if (steps[i].id === openStep) onOpen(null);
  };
  const move = (i: number, d: -1 | 1) => {
    const j = i + d;
    if (j < 0 || j >= steps.length) return;
    const next = [...steps];
    [next[i], next[j]] = [next[j], next[i]];
    onChange(next);
  };
  const insert = (type: InsertableType) => {
    const s = makeStep(type);
    const at = openStep ? steps.findIndex((x) => x.id === openStep) + 1 : steps.length;
    const next = [...steps];
    next.splice(at, 0, s);
    onChange(next);
    onOpen(s.id);
  };

  const rows: ReactNode[] = [];
  let hidden = 0;
  steps.forEach((s, i) => {
    if (isMotion(s) && !showMoves && s.id !== openStep) {
      hidden++;
      return;
    }
    if (hidden) {
      rows.push(
        <li key={`h${i}`} className="collapsed-moves" aria-hidden="true">
          · {hidden === 1 ? "1 movimiento del ratón o de la cámara" : `${hidden} movimientos del ratón o de la cámara`}
        </li>,
      );
      hidden = 0;
    }
    const meta = STEP_META[s.type];
    const Icon = meta.icon;
    const isOpen = openStep === s.id;
    rows.push(
      <li
        key={s.id}
        data-id={s.id}
        className="step"
        data-open={isOpen}
        data-hover={hover === s.id}
        data-current={i === currentIndex}
        data-trimmed={!!trim && (i < trim.start || i > trim.end)}
        data-dim={isPlaying && currentIndex > -1 && i !== currentIndex}
        onMouseEnter={() => onHover(s.id)}
        onMouseLeave={() => onHover(null)}
      >
        <div className="step-row" onClick={() => onOpen(isOpen ? null : s.id)}>
          <span className="step-n">{i + 1}</span>
          <span className="step-icon" data-lane={meta.lane} aria-hidden="true">
            <Icon size={16} />
          </span>
          <button
            className="step-main"
            style={{ all: "unset", minWidth: 0, cursor: "pointer" }}
            aria-expanded={isOpen}
            onClick={(e) => {
              e.stopPropagation();
              onOpen(isOpen ? null : s.id);
            }}
          >
            <div className="step-title">{stepTitle(s)}</div>
            <div className="step-detail">
              {holds.has(s.id)
                ? s.type === "key_down" || s.type === "mouse_down"
                  ? `Mantenida ${seconds(holds.get(s.id)!, true)}`
                  : `Tras ${seconds(holds.get(s.id)!, true)} pulsada`
                : stepDetail(s)}
              {s.delay > 0.05 && <span className="step-delay"> · tras {seconds(s.delay, true)}</span>}
            </div>
          </button>
          <div className="step-tools" onClick={(e) => e.stopPropagation()}>
            <button className="icon-btn" onClick={() => move(i, -1)} disabled={i === 0} aria-label={`Subir paso ${i + 1}`}>
              <ArrowUp size={16} />
            </button>
            <button className="icon-btn" onClick={() => move(i, 1)} disabled={i === steps.length - 1} aria-label={`Bajar paso ${i + 1}`}>
              <ArrowDown size={16} />
            </button>
            <button className="icon-btn danger" onClick={() => remove(i)} aria-label={`Eliminar paso ${i + 1}`}>
              <Trash2 size={16} />
            </button>
          </div>
        </div>
        {isOpen && <StepEditor step={s} onChange={(n) => replace(i, n)} />}
      </li>,
    );
  });
  if (hidden) {
    rows.push(
      <li key="h-end" className="collapsed-moves" aria-hidden="true">
        · {hidden === 1 ? "1 movimiento del ratón" : `${hidden} movimientos del ratón`}
      </li>,
    );
  }

  return (
    <section className="panel" aria-labelledby="steps-title">
      <div className="panel-head">
        <h2 id="steps-title">Pasos</h2>
        <div className="right">
          {moveCount > 0 && (
            <label className="switch" style={{ alignItems: "center", fontSize: "var(--fs-sm)" }}>
              <input type="checkbox" checked={showMoves} onChange={(e) => setShowMoves(e.target.checked)} />
              <span className="track" aria-hidden="true" />
              Mostrar movimientos ({moveCount})
            </label>
          )}
        </div>
      </div>
      {steps.length === 0 ? (
        <p className="empty-line">Sin pasos. Añade una espera, una página web o un programa para empezar.</p>
      ) : (
        <ol className="steps" ref={listRef}>
          {rows}
        </ol>
      )}
      <div className="steps-foot">
        <AddStepMenu onPick={insert}>
          <Plus size={16} aria-hidden="true" />
          {openStep ? "Añadir paso después del abierto" : "Añadir paso"}
          <ChevronDown size={15} aria-hidden="true" />
        </AddStepMenu>
        <span className="hint">Los cambios no se aplican hasta que pulses «Guardar cambios».</span>
      </div>
    </section>
  );
}
