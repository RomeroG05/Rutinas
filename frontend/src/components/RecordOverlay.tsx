import { Check, Trash2 } from "lucide-react";
import { clock } from "../format";
import type { EngineStatus } from "../types";

/** Cada evento grabado perfora el rollo: una tira que crece mientras grabas. */
function PunchStrip({ events }: { events: number }) {
  const holes = Math.min(Math.floor(events / 3), 400);
  const visible = Math.min(holes, 46);
  return (
    <div className="punch-strip" aria-hidden="true">
      <div className="holes">
        {Array.from({ length: visible }, (_, i) => {
          const n = holes - visible + i;
          const w = 8 + ((n * 37) % 5) * 6;
          const top = ((n * 53) % 3) - 1;
          return <span key={n} className="h" style={{ width: w, height: 10, transform: `translateY(${top * 14}px)` }} />;
        })}
      </div>
      <span className="bar" />
    </div>
  );
}

export function RecordOverlay({
  status,
  stopKey,
  onStop,
  onCancel,
}: {
  status: EngineStatus;
  stopKey: string;
  onStop: () => void;
  onCancel: () => void;
}) {
  const key = stopKey;
  const rec = status.record;
  const counting = status.state === "countdown";
  const saving = status.state === "saving";

  return (
    <div className="overlay" role="dialog" aria-modal="true" aria-labelledby="rec-title">
      <div className="rec-card">
        <div className="rec-top">
          {counting ? (
            <>
              <div className="countdown" aria-live="assertive">
                {Math.max(1, Math.ceil(status.countdown))}
              </div>
              <h2 id="rec-title">Ve a la ventana donde empieza «{rec?.name}»</h2>
              <p>Cuando la cuenta llegue a cero, todo lo que hagas con el ratón y el teclado quedará grabado.</p>
            </>
          ) : (
            <>
              <h2 id="rec-title" className="rec-heading">
                {!saving && <span className="rec-dot" aria-hidden="true" />}
                {saving ? "Guardando tu rutina…" : `Grabando «${rec?.name}»`}
              </h2>
              <p>
                Haz tu rutina con normalidad; puedes minimizar esta ventana. Cuando termines pulsa <kbd>{key}</kbd> desde
                cualquier programa.
              </p>
              {rec?.mode === "game" ? (
                <p className="rec-scope">Modo juegos: se guarda cuánto mantienes cada tecla y el movimiento de la cámara.</p>
              ) : rec?.mode === "cursor" ? (
                <p className="rec-scope">Juegos con cursor. Mantén el botón derecho para grabar un giro de cámara.</p>
              ) : (
                rec?.monitor != null && <p className="rec-scope">Solo se graba la pantalla {rec.monitor + 1}.</p>
              )}
            </>
          )}
        </div>
        {!counting && <PunchStrip events={rec?.events ?? 0} />}
        {!counting && (
          <dl className="rec-stats">
            <div>
              <dt>Tiempo</dt>
              <dd>{clock(rec?.elapsed ?? 0)}</dd>
            </div>
            <div>
              <dt>Acciones captadas</dt>
              <dd>{rec?.events ?? 0}</dd>
            </div>
            <div>
              <dt>Para terminar</dt>
              <dd>
                <kbd>{key}</kbd>
              </dd>
            </div>
          </dl>
        )}
        <div className="rec-actions">
          <button className="btn btn-ghost" onClick={onCancel} disabled={saving}>
            <Trash2 size={16} aria-hidden="true" />
            Descartar
          </button>
          {!counting && (
            <button className="btn btn-rust" onClick={onStop} disabled={saving}>
              <Check size={16} aria-hidden="true" />
              Terminar y guardar
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
