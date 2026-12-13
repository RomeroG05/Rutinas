import { useLayoutEffect, useRef, useState } from "react";
import type { Monitor, Step } from "../types";

type Mark = { id: string; n: number; m: number; rx: number; ry: number };

function marksOf(steps: Step[]): Mark[] {
  const out: Mark[] = [];
  steps.forEach((s, i) => {
    const pos = s.type === "click" || s.type === "scroll" ? s.pos : s.type === "drag" ? s.path[0]?.p : null;
    if (pos) out.push({ id: s.id, n: i + 1, m: pos.m, rx: pos.rx, ry: pos.ry });
  });
  return out;
}

/** Dibuja los monitores a escala real y, encima, dónde cae cada clic. */
export function MonitorMap({
  monitors,
  steps,
  active,
  onHover,
  height = 200,
  legend = true,
}: {
  monitors: Monitor[];
  steps?: Step[];
  active?: string | null;
  onHover?: (id: string | null) => void;
  height?: number;
  legend?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(340);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  if (!monitors.length) return <p className="hint">No se detectaron monitores.</p>;

  const minX = Math.min(...monitors.map((m) => m.x));
  const minY = Math.min(...monitors.map((m) => m.y));
  const maxX = Math.max(...monitors.map((m) => m.x + m.width));
  const maxY = Math.max(...monitors.map((m) => m.y + m.height));
  const gap = 6;
  const scale = Math.min((width - gap * monitors.length) / (maxX - minX), height / (maxY - minY));
  const h = (maxY - minY) * scale;
  const marks = steps ? marksOf(steps) : [];

  return (
    <div>
    <div className="monmap" ref={ref} style={{ height: h + 4 }} role="img" aria-label={`${monitors.length} monitores`}>
      {monitors.map((m, i) => {
        const left = (m.x - minX) * scale + i * gap;
        const top = (m.y - minY) * scale;
        const w = m.width * scale;
        const hh = m.height * scale;
        return (
          <div
            key={i}
            className="mon"
            data-primary={m.primary}
            style={{ left, top, width: w, height: hh }}
          >
            <span className="mon-num num" aria-hidden="true">
              {i + 1}
            </span>
            {marks
              .filter((k) => k.m === i)
              .map((k) => (
                <span
                  key={k.id}
                  className="mark num"
                  data-active={active === k.id}
                  style={{ left: `${k.rx * 100}%`, top: `${k.ry * 100}%` }}
                  onMouseEnter={() => onHover?.(k.id)}
                  onMouseLeave={() => onHover?.(null)}
                  title={`Paso ${k.n}`}
                >
                  {k.n}
                </span>
              ))}
          </div>
        );
      })}
    </div>
    {legend && (
    <div className="mon-legend num">
      {monitors.map((m, i) => (
        <span key={i}>
          <b>Monitor {i + 1}</b> · {m.width}×{m.height}
          {m.primary ? " · principal" : ""}
          {m.scale && m.scale !== 1 ? ` · ${Math.round(m.scale * 100)} %` : ""}
        </span>
      ))}
    </div>
    )}
    </div>
  );
}
