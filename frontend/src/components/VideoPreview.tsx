import { ChevronDown, ChevronLeft, ChevronRight, Eye, Pause, Play, Scissors, SkipBack, SkipForward, Trash2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { api } from "../api";
import { BUTTON_LABEL, holdDurations, keyLabel, stepDuration, stepTitle } from "../steps";
import type { KeyDef, MediaIndex, Monitor, RoutineMedia, Step } from "../types";
import { trimWindow, type Trim } from "./TrimBar";

const RATES = [0.25, 0.5, 1, 2];
const OPEN_KEY = "rutinas.preview.open";

/** 00:12.345 */
export function timecode(s: number): string {
  const ms = Math.max(0, Math.round(s * 1000));
  const m = Math.floor(ms / 60000);
  const sec = Math.floor((ms % 60000) / 1000);
  return `${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}.${String(ms % 1000).padStart(3, "0")}`;
}

/** Último índice con valor ≤ x (búsqueda binaria); -1 si no hay. */
function floorIndex(arr: number[], x: number): number {
  let lo = 0;
  let hi = arr.length - 1;
  let ans = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (arr[mid] <= x + 1e-6) {
      ans = mid;
      lo = mid + 1;
    } else hi = mid - 1;
  }
  return ans;
}

/** "c:w n:space v:65" → etiquetas legibles. */
function heldKeys(tokens: string): string[] {
  if (!tokens) return [];
  return tokens.split(" ").map((tok) => {
    const [kind, value] = [tok.slice(0, 1), tok.slice(2)];
    const kd: KeyDef = kind === "n" ? { name: value } : kind === "c" ? { char: value } : { vk: Number(value) };
    return keyLabel(kd);
  });
}

const nf = new Intl.NumberFormat("es", { maximumFractionDigits: 0 });
const pct = new Intl.NumberFormat("es", { maximumFractionDigits: 1 });
const mb = (b: number) => `${new Intl.NumberFormat("es", { maximumFractionDigits: 1 }).format(b / 1e6)} MB`;

/**
 * Vídeo de la grabación sincronizado con los pasos.
 * Solo muestra imágenes: nunca mueve el ratón ni pulsa teclas (modo «en seco»).
 * - Elegir un paso en el rollo o en la lista lleva el vídeo a su instante exacto.
 * - Mover el vídeo resalta el paso que ocurría en ese instante.
 */
export function VideoPreview({
  routineId,
  media,
  steps,
  screens,
  seek,
  trim = null,
  onStep,
  onDeleted,
}: {
  routineId: number;
  media: RoutineMedia;
  steps: Step[];
  screens: Monitor[];
  seek: { t: number; nonce: number } | null;
  /** Recorte en curso: marca en el vídeo lo que se quita y permite ver cómo queda. */
  trim?: Trim | null;
  onStep: (id: string | null) => void;
  onDeleted: () => void;
}) {
  const [open, setOpen] = useState(() => localStorage.getItem(OPEN_KEY) !== "0");
  const [index, setIndex] = useState<MediaIndex | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [rate, setRate] = useState(1);
  const [confirmDelete, setConfirmDelete] = useState(false);
  // Reproducir solo un tramo (p. ej. «cómo queda» el recorte): se para al llegar a `to`.
  const [bounds, setBounds] = useState<{ to: number; label: string } | null>(null);
  const tRef = useRef(0);
  const stage = useRef<HTMLDivElement>(null);
  const cache = useRef(new Map<number, HTMLImageElement>());

  useEffect(() => {
    if (!open || index) return;
    let alive = true;
    api
      .media(routineId)
      .then((m) => alive && setIndex(m))
      .catch((e) => alive && setError((e as Error).message));
    return () => {
      alive = false;
    };
  }, [open, index, routineId]);

  const duration = index ? index.t[index.t.length - 1] : media.duration;
  const go = useCallback(
    (next: number) => {
      const v = Math.min(Math.max(next, 0), duration);
      tRef.current = v;
      setT(v);
    },
    [duration],
  );

  // Reproducción del vídeo (solo imágenes) con requestAnimationFrame.
  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    let last = performance.now();
    const stop = bounds ? Math.min(bounds.to, duration) : duration;
    const loop = (now: number) => {
      const next = tRef.current + ((now - last) / 1000) * rate;
      last = now;
      if (next >= stop) {
        go(stop);
        setPlaying(false);
        setBounds(null);
        return;
      }
      go(next);
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [playing, rate, duration, go, bounds]);

  // Saltar al instante pedido desde fuera (un paso elegido en el rollo o en la lista).
  useEffect(() => {
    if (!seek) return;
    if (!open) {
      setOpen(true);
      localStorage.setItem(OPEN_KEY, "1");
    }
    setPlaying(false);
    setBounds(null);
    go(seek.t);
  }, [seek]); // eslint-disable-line react-hooks/exhaustive-deps

  const win = trim ? trimWindow(steps, trim, duration) : null;
  const cutStart = !!win && win.from > 0.01;
  const cutEnd = !!win && win.to < duration - 0.01;
  const inCut = !!win && (t < win.from - 0.001 || t > win.to + 0.001);
  const playRange = (from: number, to: number, label: string) => {
    go(from);
    setBounds({ to, label });
    setPlaying(true);
  };

  const frame = index ? Math.max(0, floorIndex(index.t, t)) : 0;

  // Precarga de los fotogramas siguientes para que el vídeo vaya fluido.
  useEffect(() => {
    if (!index) return;
    for (let n = frame + 1; n <= Math.min(frame + 8, index.t.length - 1); n++) {
      if (!cache.current.has(n)) {
        const img = new Image();
        img.src = api.frameUrl(routineId, n);
        cache.current.set(n, img);
      }
    }
    if (cache.current.size > 64) {
      for (const k of cache.current.keys()) if (Math.abs(k - frame) > 16) cache.current.delete(k);
    }
  }, [frame, index, routineId]);

  // Pasos grabados con su instante, en orden de tiempo.
  const timed = useMemo(
    () =>
      steps
        .map((s, i) => ({ s, i }))
        .filter((x) => typeof x.s.rt === "number")
        .sort((a, b) => (a.s.rt as number) - (b.s.rt as number)),
    [steps],
  );
  const holds = useMemo(() => holdDurations(steps), [steps]);
  const currentIdx = floorIndex(
    timed.map((x) => x.s.rt as number),
    t,
  );
  const current = currentIdx >= 0 ? timed[currentIdx] : null;
  const currentId = current?.s.id ?? null;
  useEffect(() => onStep(currentId), [currentId, onStep]);

  const toggle = () => {
    if (!playing && t >= duration - 0.01) go(0);
    if (playing) setBounds(null);
    setPlaying((p) => !p);
  };
  const stepTo = (dir: -1 | 1) => {
    const target = dir > 0 ? timed[currentIdx + 1] : timed[Math.max(currentIdx - (current && t - (current.s.rt as number) < 0.05 ? 1 : 0), 0)];
    if (target) {
      setPlaying(false);
      go(target.s.rt as number);
    }
  };
  const frameStep = (dir: -1 | 1) => {
    if (!index) return;
    setPlaying(false);
    const n = Math.min(Math.max(frame + dir, 0), index.t.length - 1);
    go(index.t[n]);
  };
  const onKey = (e: KeyboardEvent) => {
    if ((e.target as HTMLElement).tagName === "SELECT") return;
    const map: Record<string, () => void> = {
      " ": toggle,
      k: toggle,
      ArrowLeft: () => (e.shiftKey ? go(t - 1) : frameStep(-1)),
      ArrowRight: () => (e.shiftKey ? go(t + 1) : frameStep(1)),
      ",": () => stepTo(-1),
      ".": () => stepTo(1),
      Home: () => go(0),
      End: () => go(duration),
    };
    const fn = map[e.key];
    if (fn && (e.target as HTMLElement).getAttribute("type") !== "range") {
      e.preventDefault();
      fn();
    } else if (fn && (e.key === " " || e.key === "k")) {
      e.preventDefault();
      fn();
    }
  };

  const toggleOpen = () => {
    setOpen((o) => {
      localStorage.setItem(OPEN_KEY, o ? "0" : "1");
      return !o;
    });
    setPlaying(false);
  };

  const remove = async () => {
    try {
      await api.deleteMedia(routineId);
      onDeleted();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  // Estado en el fotograma actual.
  const [rx, ry, rw, rh] = index?.region ?? [0, 0, 1, 1];
  const cx = index ? index.x[frame] : 0;
  const cy = index ? index.y[frame] : 0;
  const inside = cx >= rx && cx < rx + rw && cy >= ry && cy < ry + rh;
  const keys = index ? heldKeys(index.keys[frame]) : [];
  const buttons = index && index.buttons[frame] ? index.buttons[frame].split(" ") : [];
  const mon = screens.findIndex((m) => cx >= m.x && cx < m.x + m.width && cy >= m.y && cy < m.y + m.height);
  const monInfo =
    mon >= 0
      ? `pantalla ${mon + 1} · ${pct.format(((cx - screens[mon].x) / screens[mon].width) * 100)} %, ${pct.format(((cy - screens[mon].y) / screens[mon].height) * 100)} %`
      : "";
  const held = (s: Step) => ["key_down", "key_up", "mouse_down", "mouse_up"].includes(s.type);
  const curDur = current
    ? held(current.s)
      ? holds.get(current.s.id)
      : stepDuration(current.s) - current.s.delay
    : undefined;

  return (
    <section className="panel preview" aria-labelledby="preview-title">
      <div className="panel-head">
        <button className="preview-toggle" aria-expanded={open} onClick={toggleOpen}>
          <ChevronDown size={18} aria-hidden="true" className="chev" />
          <h2 id="preview-title">Vídeo de la grabación</h2>
        </button>
        <span className="hint num">
          {media.frames} imágenes · {mb(media.bytes)}
        </span>
        {open &&
          (confirmDelete ? (
            <span className="preview-confirm">
              <span>¿Borrar el vídeo? Los pasos no cambian.</span>
              <button className="btn btn-sm btn-rust" onClick={remove}>
                Borrar vídeo
              </button>
              <button className="btn btn-sm btn-ghost" onClick={() => setConfirmDelete(false)}>
                Cancelar
              </button>
            </span>
          ) : (
            <button className="icon-btn" onClick={() => setConfirmDelete(true)} aria-label="Borrar el vídeo de esta rutina" title="Borrar el vídeo">
              <Trash2 size={16} />
            </button>
          ))}
      </div>
      {open && (
        <div className="panel-body preview-body" onKeyDown={onKey}>
          {error ? (
            <p className="hint">{error}</p>
          ) : !index ? (
            <div className="skeleton" style={{ aspectRatio: "16 / 6" }} />
          ) : (
            <>
              {win && (
                <div className="trim-preview" role="group" aria-label="Ver el recorte en el vídeo">
                  <span className="trim-preview-text num">
                    <Scissors size={15} aria-hidden="true" />
                    Se conserva de <strong>{timecode(win.from)}</strong> a <strong>{timecode(win.to)}</strong>
                  </span>
                  <button className="btn btn-sm btn-rust" onClick={() => playRange(win.from, win.to, "Cómo queda")}>
                    <Eye size={15} aria-hidden="true" />
                    Ver cómo queda
                  </button>
                  <button
                    className="btn btn-sm btn-ghost"
                    disabled={!cutStart}
                    onClick={() => playRange(Math.max(0, win.from - 4), win.from, "Inicio que se quita")}
                  >
                    Ver el inicio que se quita
                  </button>
                  <button
                    className="btn btn-sm btn-ghost"
                    disabled={!cutEnd}
                    onClick={() => playRange(win.to, Math.min(duration, win.to + 4), "Final que se quita")}
                  >
                    Ver el final que se quita
                  </button>
                </div>
              )}
              <div
                className="stage"
                data-cut={inCut}
                ref={stage}
                tabIndex={0}
                aria-label={`Vídeo en ${timecode(t)}. Espacio para reproducir o pausar, flechas para avanzar imagen a imagen, coma y punto para ir al paso anterior o siguiente.`}
                // El marco tiene la proporción exacta de la imagen: cursor y teclas caen en su sitio.
                style={{
                  aspectRatio: `${index.width} / ${index.height}`,
                  width: `min(100%, calc(62vh * ${(index.width / index.height).toFixed(4)}))`,
                }}
                onClick={toggle}
              >
                <img src={api.frameUrl(routineId, frame)} alt="" draggable={false} />
                {inside && (
                  <span
                    className="cursor-mark"
                    data-pressed={buttons.length > 0}
                    style={{ left: `${((cx - rx) / rw) * 100}%`, top: `${((cy - ry) / rh) * 100}%` }}
                    aria-hidden="true"
                  />
                )}
                <div className="stage-time num" aria-hidden="true">
                  <strong>{timecode(t)}</strong>
                  <span>{nf.format(Math.round(t * 1000))} ms</span>
                </div>
                {(keys.length > 0 || buttons.length > 0) && (
                  <div className="stage-keys" aria-hidden="true">
                    {keys.map((k, i) => (
                      <kbd key={`k${i}`}>{k}</kbd>
                    ))}
                    {buttons.map((b) => (
                      <kbd key={b} className="btn-chip">
                        Botón {BUTTON_LABEL[b as keyof typeof BUTTON_LABEL] ?? b}
                      </kbd>
                    ))}
                  </div>
                )}
                {inCut && (
                  <span className="stage-cut" aria-hidden="true">
                    <Scissors size={15} />
                    Esta parte se quita
                  </span>
                )}
                {bounds && playing && <span className="stage-range">{bounds.label}</span>}
                {!playing && (
                  <span className="stage-play" aria-hidden="true">
                    <Play size={26} fill="currentColor" />
                  </span>
                )}
              </div>

              <div className="scrub">
                <input
                  type="range"
                  min={0}
                  max={duration}
                  step={0.001}
                  value={t}
                  aria-label="Posición del vídeo"
                  aria-valuetext={timecode(t)}
                  onChange={(e) => {
                    setPlaying(false);
                    setBounds(null);
                    go(Number(e.target.value));
                  }}
                />
                {win && (
                  <div className="scrub-trim" aria-hidden="true">
                    {cutStart && <i className="cut" style={{ left: 0, width: `${(win.from / duration) * 100}%` }} />}
                    {cutEnd && <i className="cut" style={{ left: `${(win.to / duration) * 100}%`, right: 0 }} />}
                    <i
                      className="keep"
                      style={{ left: `${(win.from / duration) * 100}%`, width: `${((win.to - win.from) / duration) * 100}%` }}
                    />
                  </div>
                )}
                <div className="scrub-ticks" aria-hidden="true">
                  {timed.map(({ s }) => (
                    <i key={s.id} data-current={s.id === currentId} style={{ left: `${((s.rt as number) / Math.max(duration, 0.001)) * 100}%` }} />
                  ))}
                </div>
              </div>

              <div className="transport">
                <button className="icon-btn" onClick={() => stepTo(-1)} aria-label="Paso anterior" title="Paso anterior (,)">
                  <SkipBack size={17} />
                </button>
                <button className="icon-btn" onClick={() => frameStep(-1)} aria-label="Imagen anterior" title="Imagen anterior (←)">
                  <ChevronLeft size={18} />
                </button>
                <button className="btn btn-sm play-btn" onClick={toggle} aria-label={playing ? "Pausar" : "Reproducir el vídeo"}>
                  {playing ? <Pause size={16} fill="currentColor" /> : <Play size={16} fill="currentColor" />}
                </button>
                <button className="icon-btn" onClick={() => frameStep(1)} aria-label="Imagen siguiente" title="Imagen siguiente (→)">
                  <ChevronRight size={18} />
                </button>
                <button className="icon-btn" onClick={() => stepTo(1)} aria-label="Paso siguiente" title="Paso siguiente (.)">
                  <SkipForward size={17} />
                </button>
                <span className="transport-time num">
                  {timecode(t)} <span className="muted">/ {timecode(duration)}</span>
                </span>
                <label className="rate">
                  <span className="sr-only">Velocidad del vídeo</span>
                  <select className="select select-sm" value={rate} onChange={(e) => setRate(Number(e.target.value))}>
                    {RATES.map((r) => (
                      <option key={r} value={r}>
                        {String(r).replace(".", ",")}×
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <dl className="preview-state num" aria-live="off">
                <div>
                  <dt>Paso</dt>
                  <dd>{current ? `${current.i + 1} · ${stepTitle(current.s)}` : "Antes del primer paso"}</dd>
                </div>
                <div>
                  <dt>Cursor</dt>
                  <dd>
                    x {nf.format(cx)}, y {nf.format(cy)}
                    {monInfo && <span className="muted"> · {monInfo}</span>}
                  </dd>
                </div>
                <div>
                  <dt>Pulsado</dt>
                  <dd>
                    {keys.length || buttons.length
                      ? [...keys, ...buttons.map((b) => `botón ${BUTTON_LABEL[b as keyof typeof BUTTON_LABEL] ?? b}`)].join(" + ")
                      : "Nada"}
                  </dd>
                </div>
                <div>
                  <dt>{current && held(current.s) ? "Tiempo pulsada" : "Duración del paso"}</dt>
                  <dd>{curDur !== undefined ? `${nf.format(Math.round(curDur * 1000))} ms` : "—"}</dd>
                </div>
              </dl>
              <p className="hint">
                Vista previa: solo muestra lo que se grabó. No mueve tu ratón ni pulsa teclas.
                {index.truncated && " El vídeo se cortó al llegar al tamaño máximo; la rutina está completa."}
              </p>
            </>
          )}
        </div>
      )}
    </section>
  );
}
