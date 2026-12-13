import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { clock, seconds } from "../format";
import { LANES, holdDurations, placeSteps, stepDuration, stepTitle } from "../steps";
import type { EngineStatus, Step } from "../types";
import type { Trim } from "./TrimBar";

const TICKS = [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800];

/** El rollo perforado: cada paso es una perforación colocada en su momento exacto. */
export function Timeline({
  steps,
  speed,
  hover,
  onHover,
  onPick,
  playing,
  trim = null,
}: {
  trim?: Trim | null;
  steps: Step[];
  speed: number;
  hover: string | null;
  onHover: (id: string | null) => void;
  onPick: (id: string) => void;
  playing: EngineStatus | null;
}) {
  const wrap = useRef<HTMLDivElement>(null);
  const head = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  const [tip, setTip] = useState<{ x: number; y: number; text: string } | null>(null);

  useLayoutEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const { placed, total } = useMemo(() => placeSteps(steps, speed), [steps, speed]);
  // Modo juego: cada tecla o botón mantenido se dibuja como una barra de su duración.
  const holds = useMemo(() => holdDurations(steps, speed), [steps, speed]);
  const span = Math.max(total, 1);
  const scale = Math.max((width - 8) / span, width < 600 ? 16 : 6);

  // Lo que ocurre a la vez (W mantenida mientras saltas o mueves la cámara) va en
  // pistas paralelas dentro del carril, para que ninguna perforación tape a otra.
  const lanesLayout = useMemo(() => {
    const minT = 14 / scale;
    return [0, 1, 2].map((lane) => {
      const items = placed
        .filter((p) => p.lane === lane && !((p.step.type === "key_up" || p.step.type === "mouse_up") && holds.has(p.step.id)))
        .map((p) => {
          const held = p.step.type === "key_down" || p.step.type === "mouse_down" ? holds.get(p.step.id) : undefined;
          const len = held ?? p.length;
          return { p, held, len, track: 0 };
        });
      const ends: number[] = [];
      for (const it of items) {
        const start = it.p.start;
        let k = ends.findIndex((e) => e <= start + 1e-6);
        if (k === -1) k = ends.length < 3 ? ends.length : ends.length - 1;
        ends[k] = Math.max(ends[k] ?? 0, start + Math.max(it.len, minT));
        it.track = k;
      }
      return { items, tracks: Math.max(ends.length, 1) };
    });
  }, [placed, holds, scale]);
  const inner = span * scale;
  const tickStep = TICKS.find((t) => t * scale >= 72) ?? 3600;
  const ticks = Array.from({ length: Math.floor(span / tickStep) + 1 }, (_, i) => i * tickStep);

  const play = playing?.play;
  const active = playing?.state === "playing" && play?.phase === "step";
  const currentIndex = active ? (play?.step_index ?? -1) : -1;

  // Recorte: zonas que se quitarán, sombreadas en el rollo.
  const cut = (i: number) => (i >= placed.length ? total : placed[i].start - (placed[i].step.delay || 0) / speed);
  const cutStart = trim ? cut(trim.start) * scale : 0;
  const cutEnd = trim ? cut(trim.end + 1) * scale : 0;

  // Barra lectora: avanza suavemente entre las actualizaciones del servidor.
  useEffect(() => {
    if (!active || !play || play.step_offset === undefined || !play.step_started) {
      if (head.current) head.current.style.opacity = "0";
      return;
    }
    const cur = steps[currentIndex];
    const end = play.step_offset + (cur ? stepDuration(cur, speed) : 0);
    let raf = 0;
    const frame = () => {
      const t = Math.min(play.step_offset! + (Date.now() / 1000 - play.step_started!), end);
      if (head.current) {
        head.current.style.opacity = "1";
        head.current.style.transform = `translateX(${t * scale}px)`;
      }
      raf = requestAnimationFrame(frame);
    };
    frame();
    return () => cancelAnimationFrame(raf);
  }, [active, play?.step_offset, play?.step_started, currentIndex, scale, speed, steps, play]);

  if (steps.length === 0) {
    return (
      <div className="roll-sheet">
        <p className="empty-line">Este rollo está en blanco. Añade pasos desde la lista de abajo.</p>
      </div>
    );
  }

  return (
    <div className="roll-sheet" aria-label="Línea de tiempo de la rutina">
      <div className="roll-lanes-label" aria-hidden="true">
        {LANES.map((l) => (
          <span key={l}>{l}</span>
        ))}
      </div>
      <div className="roll-scroll" ref={wrap}>
        <div style={{ width: inner, position: "relative" }}>
          <div className="ruler" aria-hidden="true">
            {ticks.map((t) => (
              <span key={t} style={{ left: t * scale }}>
                {tickStep < 1 ? t.toFixed(1).replace(".", ",") : clock(t)}
              </span>
            ))}
          </div>
          <div className="lanes">
            {ticks.map((t) => (
              <i key={t} className="tick-rule" style={{ left: t * scale }} aria-hidden="true" />
            ))}
            {lanesLayout.map(({ items, tracks }, lane) => (
              <div className="lane" key={lane}>
                {items.map(({ p, held, len, track }) => {
                    const isMove = p.step.type === "move";
                    const w = Math.max(len * scale, isMove ? 6 : 12);
                    const trackH = tracks > 1 ? Math.floor((38 - (tracks - 1) * 3) / tracks) : 0;
                    const geometry = tracks > 1 ? { top: 4 + track * (trackH + 3), height: trackH } : {};
                    const label = `Paso ${p.index + 1}: ${stepTitle(p.step)}${held !== undefined ? ` · ${seconds(held, true)}` : ""}`;
                    return (
                      <button
                        key={p.step.id}
                        className="slot"
                        data-type={p.step.type}
                        data-lane={lane}
                        data-hover={hover === p.step.id}
                        data-current={p.index === currentIndex}
                        data-done={currentIndex > -1 && p.index < currentIndex}
                        data-trimmed={!!trim && (p.index < trim.start || p.index > trim.end)}
                        style={{ left: p.start * scale, width: w, ...geometry }}
                        aria-label={label}
                        tabIndex={isMove ? -1 : 0}
                        onMouseEnter={(e) => {
                          onHover(p.step.id);
                          const r = e.currentTarget.getBoundingClientRect();
                          setTip({ x: r.left + r.width / 2, y: r.top, text: label });
                        }}
                        onMouseLeave={() => {
                          onHover(null);
                          setTip(null);
                        }}
                        onFocus={() => onHover(p.step.id)}
                        onBlur={() => onHover(null)}
                        onClick={() => onPick(p.step.id)}
                      />
                    );
                  })}
              </div>
            ))}
            {trim && (
              <>
                <div className="trim-shade" style={{ left: 0, width: cutStart }} aria-hidden="true" />
                <div className="trim-shade" style={{ left: cutEnd, width: Math.max(inner - cutEnd, 0) }} aria-hidden="true" />
                <i className="trim-cut" style={{ left: cutStart }} aria-hidden="true" />
                <i className="trim-cut" style={{ left: cutEnd }} aria-hidden="true" />
              </>
            )}
            <div className="playhead" ref={head} style={{ opacity: 0, left: 0 }} aria-hidden="true" />
          </div>
        </div>
      </div>
      {tip && (
        <div className="slot-tip" style={{ left: tip.x, top: tip.y }}>
          {tip.text}
        </div>
      )}
    </div>
  );
}
