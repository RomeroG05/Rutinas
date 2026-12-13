import { Copy, Download, Monitor, MoreHorizontal, Play, Repeat, Scissors, Timer, Trash2 } from "lucide-react";
import { applyTrim, TrimBar, trimWindow, type Trim } from "./TrimBar";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import { ago, plural, repeatLabel, seconds } from "../format";
import { go, useDebounced } from "../hooks";
import { placeSteps } from "../steps";
import type { EngineStatus, PlayOptions, Routine, Step, SystemInfo } from "../types";
import { MonitorMap } from "./MonitorMap";
import { PlayOptionsPanel } from "./PlayOptionsPanel";
import { StepList } from "./StepList";
import { Timeline } from "./Timeline";
import { VideoPreview } from "./VideoPreview";

type Props = {
  id: number;
  status: EngineStatus | null;
  system: SystemInfo | null;
  dataVersion: number;
  canPlay: boolean;
  onChanged: () => void;
  toast: (text: string, tone?: "ok" | "error" | "info") => void;
  refreshStatus: () => void;
};

function MoreMenu({ routine, onDuplicate, onDelete }: { routine: Routine; onDuplicate: () => void; onDelete: () => void }) {
  const [open, setOpen] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) {
        setOpen(false);
        setConfirm(false);
      }
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  return (
    <div className="menu-wrap" ref={ref}>
      <button className="btn btn-lg" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)} aria-label="Más acciones">
        <MoreHorizontal size={20} />
      </button>
      {open && (
        <div className="menu" data-side="down" role="menu">
          {confirm ? (
            <>
              <p style={{ padding: "8px 10px", maxWidth: 280 }}>
                ¿Eliminar «{routine.name}»? Se borrará también su historial. No se puede deshacer.
              </p>
              <div style={{ display: "flex", gap: 8, padding: "0 10px 8px" }}>
                <button className="btn btn-danger btn-sm" style={{ display: "inline-flex" }} onClick={onDelete} autoFocus>
                  Sí, eliminar
                </button>
                <button className="btn btn-ghost btn-sm" style={{ display: "inline-flex" }} onClick={() => setConfirm(false)}>
                  Cancelar
                </button>
              </div>
            </>
          ) : (
            <>
              <button role="menuitem" onClick={() => (setOpen(false), onDuplicate())}>
                <Copy size={18} aria-hidden="true" />
                <div>
                  <strong>Duplicar</strong>
                  <span>Una copia para probar cambios</span>
                </div>
              </button>
              <button role="menuitem" onClick={() => (setOpen(false), (location.href = api.exportUrl(routine.id)))}>
                <Download size={18} aria-hidden="true" />
                <div>
                  <strong>Exportar a un archivo</strong>
                  <span>Para guardarla o pasarla a otro PC</span>
                </div>
              </button>
              <button role="menuitem" className="danger" onClick={() => setConfirm(true)}>
                <Trash2 size={18} aria-hidden="true" />
                <div>
                  <strong>Eliminar</strong>
                  <span>Borra la rutina para siempre</span>
                </div>
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}

export function RollView({ id, status, system, dataVersion, canPlay, onChanged, toast, refreshStatus }: Props) {
  const [routine, setRoutine] = useState<Routine | null>(null);
  const [steps, setSteps] = useState<Step[]>([]);
  const [name, setName] = useState("");
  const [options, setOptions] = useState<PlayOptions | null>(null);
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [hover, setHover] = useState<string | null>(null);
  const [openStep, setOpenStep] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [trim, setTrim] = useState<Trim | null>(null);
  // Vídeo: paso que ocurre en el instante mostrado, y saltos pedidos desde el rollo o la lista.
  const [previewStep, setPreviewStep] = useState<string | null>(null);
  const [seek, setSeek] = useState<{ t: number; nonce: number } | null>(null);
  const dirtyRef = useRef(false);
  dirtyRef.current = dirty;

  const load = useCallback(async () => {
    try {
      const r = await api.routine(id);
      setRoutine(r);
      if (!dirtyRef.current) {
        setSteps(r.steps);
        setName(r.name);
      }
      setOptions((o) => o ?? r.options);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load, dataVersion]);

  // Elegir un paso (en el rollo o en la lista) lleva el vídeo a su instante exacto.
  useEffect(() => {
    const rt = steps.find((s) => s.id === openStep)?.rt;
    if (openStep && typeof rt === "number") setSeek({ t: rt, nonce: Date.now() });
  }, [openStep]); // eslint-disable-line react-hooks/exhaustive-deps

  // Aviso si se intenta cerrar la pestaña con cambios sin guardar.
  useEffect(() => {
    if (!dirty) return;
    const h = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, [dirty]);

  const saveOptions = useDebounced(async (o: PlayOptions) => {
    try {
      await api.updateRoutine(id, { options: o });
      onChanged();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  }, 500);

  if (error) return <p className="empty-line">{error}</p>;
  if (!routine || !options) {
    return (
      <div aria-busy="true">
        <div className="skeleton" style={{ height: 48, width: 360, marginBottom: 18 }} />
        <div className="skeleton" style={{ height: 150, marginBottom: 18 }} />
        <div className="skeleton" style={{ height: 320 }} />
      </div>
    );
  }

  const playing = status?.mode === "play" && status.play?.routine_id === id ? status : null;
  const shown = playing?.play?.options ?? options;
  const { total } = placeSteps(steps, shown.speed);

  const updateSteps = (next: Step[]) => {
    setSteps(next);
    setDirty(true);
  };

  const save = async (): Promise<boolean> => {
    setSaving(true);
    try {
      const r = await api.updateRoutine(id, { steps, name: name.trim() || routine.name });
      setRoutine(r);
      setSteps(r.steps);
      setName(r.name);
      setDirty(false);
      onChanged();
      toast("Cambios guardados.", "ok");
      return true;
    } catch (e) {
      toast((e as Error).message, "error");
      return false;
    } finally {
      setSaving(false);
    }
  };

  const discard = () => {
    setSteps(routine.steps);
    setName(routine.name);
    setDirty(false);
  };

  const rename = async () => {
    const n = name.trim();
    if (!n) return setName(routine.name);
    if (n === routine.name || dirty) return;
    try {
      const r = await api.updateRoutine(id, { name: n });
      setRoutine(r);
      onChanged();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const play = async () => {
    if (dirty && !(await save())) return;
    try {
      await api.play(id, options);
      refreshStatus();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const changeOptions = (o: PlayOptions) => {
    setOptions(o);
    saveOptions(o);
  };

  const duplicate = async () => {
    try {
      const r = await api.duplicate(id);
      onChanged();
      toast(`Creada «${r.name}».`, "ok");
      go(`/r/${r.id}`);
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const remove = async () => {
    try {
      await api.deleteRoutine(id);
      toast(`«${routine.name}» eliminada.`, "info");
      setDirty(false);
      onChanged();
      go("/");
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const currentIndex = playing?.play?.phase === "step" ? (playing.play.step_index ?? -1) : -1;
  const hasLook = steps.some((s) => s.type === "look");
  const hasCursor = steps.some((s) => (s.type === "move" && s.timed) ||
    ((s.type === "mouse_down" || s.type === "mouse_up" || s.type === "wheel") && s.pos));
  const monitors = system?.monitors ?? [];
  const sameLayout =
    monitors.length === routine.screens.length &&
    monitors.every((m, i) => {
      const s = routine.screens[i];
      return s && s.x === m.x && s.y === m.y && s.width === m.width && s.height === m.height;
    });

  return (
    <section className="open" aria-labelledby="routine-title">
      <div className="open-head">
        <div style={{ flex: 1, minWidth: 0 }}>
          <label htmlFor="routine-title" className="sr-only">
            Nombre de la rutina
          </label>
          <input
            id="routine-title"
            className="title-input"
            value={name}
            maxLength={120}
            onChange={(e) => {
              setName(e.target.value);
            }}
            onBlur={rename}
            onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
          />
          <div className="open-meta num">
            <span>{plural(steps.length, "paso", "pasos")}</span>
            <span>
              <Timer size={14} aria-hidden="true" />
              {seconds(total)} por vuelta
            </span>
            <span>
              <Repeat size={14} aria-hidden="true" />
              {repeatLabel(shown.repeat)}
            </span>
            <span>
              <Monitor size={14} aria-hidden="true" />
              grabada en {plural(routine.screens.length, "monitor", "monitores")}
            </span>
            <span>{routine.play_count ? `reproducida ${routine.play_count} ${routine.play_count === 1 ? "vez" : "veces"}, la última ${ago(routine.last_played_at)}` : "aún sin reproducir"}</span>
          </div>
        </div>
        <div className="open-actions">
          <button className="btn btn-felt btn-lg" onClick={play} disabled={!canPlay || steps.length === 0 || saving}>
            <Play size={18} fill="currentColor" aria-hidden="true" />
            Reproducir
          </button>
          <button
            className="btn btn-ghost btn-lg"
            onClick={() => {
              setTrim(trim ? null : { start: 0, end: steps.length - 1 });
              // Al empezar a recortar, el vídeo se abre en el inicio para ver qué se quita.
              if (!trim && routine.media?.video) setSeek({ t: 0, nonce: Date.now() });
            }}
            disabled={!!playing || steps.length < 2}
            aria-pressed={!!trim}
            aria-label="Recortar"
            title="Recortar el inicio o el final"
          >
            <Scissors size={17} aria-hidden="true" />
            <span className="wide-only">Recortar</span>
          </button>
          <MoreMenu routine={routine} onDuplicate={duplicate} onDelete={remove} />
        </div>
      </div>

      <Timeline
        steps={steps}
        speed={shown.speed}
        hover={hover ?? previewStep}
        onHover={setHover}
        onPick={(sid) => setOpenStep(sid)}
        playing={playing}
        trim={trim && !playing ? trim : null}
      />

      {trim && !playing && (
        <TrimBar
          steps={steps}
          speed={shown.speed}
          trim={trim}
          onChange={(next) => {
            // Lleva el vídeo al punto exacto del corte que se está moviendo.
            const dur = routine.media?.duration ?? 0;
            const win = routine.media?.video ? trimWindow(steps, next, dur) : null;
            if (win && trim) {
              if (next.start !== trim.start) setSeek({ t: win.from, nonce: Date.now() });
              else if (next.end !== trim.end) setSeek({ t: Math.max(win.from, win.to - 0.05), nonce: Date.now() });
            }
            setTrim(next);
          }}
          onHover={setHover}
          onCancel={() => setTrim(null)}
          onApply={() => {
            const kept = applyTrim(steps, trim);
            updateSteps(kept);
            setTrim(null);
            setOpenStep(null);
            toast(`Rutina recortada a ${kept.length} pasos. Pulsa «Guardar cambios» para conservarla.`, "info");
          }}
        />
      )}

      {routine.media?.video && !playing && (
        <VideoPreview
          routineId={id}
          media={routine.media}
          steps={steps}
          screens={routine.screens}
          seek={seek}
          trim={trim}
          onStep={setPreviewStep}
          onDeleted={() => {
            setPreviewStep(null);
            load();
            toast("Vídeo borrado. La rutina sigue igual.", "info");
          }}
        />
      )}

      <div className="open-grid">
        <StepList
          steps={steps}
          onChange={updateSteps}
          hover={hover ?? previewStep}
          onHover={setHover}
          openStep={openStep}
          onOpen={setOpenStep}
          currentIndex={currentIndex}
          isPlaying={!!playing && playing.state === "playing"}
          trim={trim && !playing ? trim : null}
        />
        <div className="side">
          <PlayOptionsPanel
            options={shown}
            locked={!!playing}
            onChange={changeOptions}
            monitors={monitors}
            perIteration={total}
            abortKey={system?.settings.labels.abort_play_key ?? "F10"}
            isGame={hasCursor || hasLook || steps.some((s) => s.type === "key_down")}
            hasCamera={hasLook && !hasCursor}
            hasCursorSamples={hasLook && !hasCursor && !!routine.media?.video}
            hasClickVideo={!!routine.media?.video && (hasCursor || !!shown.cursor_recovery ||
              steps.some((s) => s.type === "click" && s.rt !== undefined))}
            hasAnchor={!!routine.media?.anchor}
            anchorUrl={routine.media?.anchor ? api.anchorUrl(id) : null}
          />
          <section className="panel" aria-labelledby="where-title">
            <div className="panel-head">
              <h2 id="where-title">Dónde ocurre</h2>
            </div>
            <div className="panel-body">
              <MonitorMap monitors={routine.screens.length ? routine.screens : monitors} steps={steps} active={hover} onHover={setHover} />
              {!sameLayout && routine.screens.length > 0 && (
                <p className="hint">
                  Se grabó con {plural(routine.screens.length, "monitor", "monitores")} distintos a los de ahora
                  ({monitors.length}). Rutinas recolocará cada clic en el monitor equivalente, conservando la distancia a
                  los bordes.
                </p>
              )}
            </div>
          </section>
        </div>
      </div>

      {dirty && (
        <div className="savebar" role="region" aria-label="Cambios sin guardar">
          <span>Tienes cambios sin guardar</span>
          <button className="btn btn-ghost btn-sm" onClick={discard} disabled={saving}>
            Descartar
          </button>
          <button className="btn btn-rust btn-sm" onClick={save} disabled={saving}>
            {saving ? "Guardando…" : "Guardar cambios"}
          </button>
        </div>
      )}
    </section>
  );
}
