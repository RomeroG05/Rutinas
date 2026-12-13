import { Circle, Play, Upload } from "lucide-react";
import { useRef } from "react";
import { api } from "../api";
import { ago, plural, seconds } from "../format";
import { go } from "../hooks";
import type { EngineStatus, RoutineSummary, SystemInfo } from "../types";
import { RollView } from "./RollView";

function MiniRoll({ timeline, duration }: { timeline: RoutineSummary["timeline"]; duration: number }) {
  const total = Math.max(duration, 1);
  return (
    <svg className="roll-mini" viewBox="0 0 200 34" preserveAspectRatio="none" aria-hidden="true">
      {timeline.map(([lane, start, len], i) => (
        <rect
          key={i}
          x={(start / total) * 196 + 2}
          y={5 + lane * 9}
          width={Math.max((len / total) * 196, 3)}
          height={6}
          rx={3}
          fill={lane === 2 ? "#3b5546" : "#2a1f1a"}
        />
      ))}
    </svg>
  );
}

function RollCard({
  r,
  selected,
  canPlay,
  onPlay,
}: {
  r: RoutineSummary;
  selected: boolean;
  canPlay: boolean;
  onPlay: () => void;
}) {
  return (
    <article className="roll" data-selected={selected}>
      <a href={`#/r/${r.id}`} aria-current={selected ? "true" : undefined}>
        <span className="roll-name">{r.name}</span>
      </a>
      <div className="roll-meta num">
        {plural(r.step_count, "paso", "pasos")} · {seconds(r.duration)}
      </div>
      <MiniRoll timeline={r.timeline} duration={r.duration} />
      <div className="roll-foot">{r.play_count ? `Reproducida ${ago(r.last_played_at)}` : "Aún sin reproducir"}</div>
      <button className="quick" onClick={onPlay} disabled={!canPlay} aria-label={`Reproducir ${r.name}`} title="Reproducir">
        <Play size={14} fill="currentColor" />
      </button>
    </article>
  );
}

function EmptyShelf({
  onRecord,
  canRecord,
  stopKey,
  startKey,
}: {
  onRecord: () => void;
  canRecord: boolean;
  stopKey: string;
  startKey: string;
}) {
  return (
    <section className="empty">
      <div>
        <h2>Graba tu primera rutina</h2>
        <p>
          Rutinas aprende mirando: haz una vez lo que repites cada día (abrir el navegador, buscar tu música, cerrar
          ventanas…) y luego repítelo con un clic, las veces que quieras.
        </p>
        <button className="btn btn-rust btn-lg" onClick={onRecord} disabled={!canRecord}>
          <Circle size={14} fill="currentColor" aria-hidden="true" />
          Grabar nueva rutina
        </button>
      </div>
      <ol>
        <li>
          <span className="hole">1</span>
          <div>
            <strong>Pulsa «Grabar nueva rutina»</strong>
            <span>
              Ponle un nombre y ve a la ventana donde quieras empezar.
              {startKey && (
                <>
                  {" "}
                  O pulsa <kbd>{startKey}</kbd> desde cualquier programa.
                </>
              )}
            </span>
          </div>
        </li>
        <li>
          <span className="hole">2</span>
          <div>
            <strong>Usa tu PC con normalidad</strong>
            <span>Se graban los clics, lo que escribes, los atajos y el desplazamiento.</span>
          </div>
        </li>
        <li>
          <span className="hole">3</span>
          <div>
            <strong>
              Pulsa <kbd>{stopKey}</kbd> para terminar
            </strong>
            <span>Después podrás revisar cada paso, cambiar tiempos y elegir cuántas veces se repite.</span>
          </div>
        </li>
      </ol>
    </section>
  );
}

export function Library({
  routines,
  selectedId,
  status,
  system,
  dataVersion,
  canPlay,
  canRecord,
  onChanged,
  onRecord,
  toast,
  refreshStatus,
}: {
  routines: RoutineSummary[] | null;
  selectedId: number | null;
  status: EngineStatus | null;
  system: SystemInfo | null;
  dataVersion: number;
  canPlay: boolean;
  canRecord: boolean;
  onChanged: () => void;
  onRecord: () => void;
  toast: (text: string, tone?: "ok" | "error" | "info") => void;
  refreshStatus: () => void;
}) {
  const fileRef = useRef<HTMLInputElement>(null);

  if (routines === null) {
    return (
      <div aria-busy="true">
        <div className="skeleton" style={{ height: 150, marginBottom: 22 }} />
        <div className="skeleton" style={{ height: 380 }} />
      </div>
    );
  }

  const current = selectedId ?? routines[0]?.id ?? null;
  const exists = routines.some((r) => r.id === current);

  const quickPlay = async (r: RoutineSummary) => {
    try {
      await api.play(r.id, r.options);
      refreshStatus();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const importFile = async (file: File) => {
    try {
      const data = JSON.parse(await file.text());
      const r = await api.importRoutine(data);
      toast(`«${r.name}» importada.`, "ok");
      onChanged();
      go(`/r/${r.id}`);
    } catch (e) {
      toast(e instanceof SyntaxError ? "Ese archivo no es una rutina válida." : (e as Error).message, "error");
    }
  };

  return (
    <>
      <div className="shelf-head">
        <h1>Mis rutinas</h1>
        {routines.length > 0 && <span className="count num">{routines.length}</span>}
        <div className="actions">
          <button className="btn btn-ghost btn-sm" onClick={() => fileRef.current?.click()}>
            <Upload size={15} aria-hidden="true" />
            Importar
          </button>
          <input
            ref={fileRef}
            type="file"
            accept=".json,application/json"
            hidden
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) importFile(f);
              e.target.value = "";
            }}
          />
        </div>
      </div>

      {routines.length === 0 ? (
        <EmptyShelf onRecord={onRecord} canRecord={canRecord} stopKey={system?.settings.labels.stop_record_key ?? "F9"}
          startKey={system?.settings.labels.start_record_key ?? ""}
        />
      ) : (
        <>
          <div className="shelf" role="list" aria-label="Rutinas guardadas">
            {routines.map((r) => (
              <div role="listitem" key={r.id}>
                <RollCard r={r} selected={r.id === current} canPlay={canPlay} onPlay={() => quickPlay(r)} />
              </div>
            ))}
          </div>
          {current !== null && exists ? (
            <RollView
              key={current}
              id={current}
              status={status}
              system={system}
              dataVersion={dataVersion}
              canPlay={canPlay}
              onChanged={onChanged}
              toast={toast}
              refreshStatus={refreshStatus}
            />
          ) : (
            <p className="empty-line">Esa rutina ya no existe. Elige otra del estante.</p>
          )}
        </>
      )}
    </>
  );
}
