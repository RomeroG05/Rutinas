import { Infinity as InfinityIcon, Info } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { api } from "../api";
import { seconds } from "../format";
import { go } from "../hooks";
import type { AiProviderId, AiStatus, Monitor, PlayOptions } from "../types";

const SPEEDS = [0.5, 1, 1.5, 2, 3];
const COORDS: { value: PlayOptions["coords"]; label: string; help: string }[] = [
  {
    value: "auto",
    label: "Automático (recomendado)",
    help: "Si tus pantallas son las mismas que al grabar, cada clic cae en el píxel exacto. Si cambiaron, se adapta solo.",
  },
  {
    value: "smart",
    label: "Adaptar a cada monitor",
    help: "Cerca de los bordes (barra de direcciones, botón cerrar, barra de tareas) conserva la distancia al borde; en el centro, la proporción.",
  },
  {
    value: "proportional",
    label: "Proporcional",
    help: "Cada clic va al mismo porcentaje del ancho y del alto del monitor.",
  },
  { value: "absolute", label: "Píxel exacto", help: "Usa las coordenadas tal cual se grabaron, sin adaptar nada." },
];

const fmtSpeed = (s: number) => `${String(s).replace(".", ",")}×`;

export function PlayOptionsPanel({
  options,
  onChange,
  monitors,
  perIteration,
  abortKey,
  locked = false,
  isGame = false,
  hasCamera = false,
  hasCursorSamples = false,
  hasClickVideo = false,
  hasAnchor = false,
  anchorUrl = null,
}: {
  options: PlayOptions;
  onChange: (o: PlayOptions) => void;
  monitors: Monitor[];
  perIteration: number;
  abortKey: string;
  locked?: boolean;
  isGame?: boolean;
  hasCamera?: boolean;
  hasCursorSamples?: boolean;
  hasClickVideo?: boolean;
  hasAnchor?: boolean;
  anchorUrl?: string | null;
}) {
  const id = useId();
  const set = (patch: Partial<PlayOptions>) => onChange({ ...options, ...patch });
  const custom = options.repeat > 2;
  const [customText, setCustomText] = useState(String(custom ? options.repeat : 5));
  const [customMode, setCustomMode] = useState(custom);

  useEffect(() => {
    setCustomMode(options.repeat > 2);
    if (options.repeat > 2) setCustomText(String(options.repeat));
  }, [options.repeat]);

  const choose = (n: number | "custom") => {
    if (n === "custom") {
      setCustomMode(true);
      const v = Math.max(3, parseInt(customText, 10) || 5);
      set({ repeat: v });
    } else {
      setCustomMode(false);
      set({ repeat: n });
    }
  };

  const key = abortKey;
  const totalTime =
    options.repeat === 0 ? null : perIteration * options.repeat + options.pause_between * Math.max(options.repeat - 1, 0);
  const coordHelp = COORDS.find((c) => c.value === options.coords)?.help;

  return (
    <section className="panel" aria-labelledby="opts-title">
      <div className="panel-head">
        <h2 id="opts-title">{locked ? "Ajustes de esta reproducción" : "Cómo se reproduce"}</h2>
      </div>
      <fieldset className="panel-body" disabled={locked}>
        <legend className="sr-only">Opciones de reproducción</legend>
        {locked && <p className="hint">Para cambiarlos, detén la reproducción.</p>}
        <div className="field">
          <span className="field-label" id={`${id}r`}>
            Repeticiones
          </span>
          <div className="segmented seg-repeat" role="group" aria-labelledby={`${id}r`}>
            <button aria-pressed={options.repeat === 1 && !customMode} onClick={() => choose(1)}>
              1 vez
            </button>
            <button aria-pressed={options.repeat === 2 && !customMode} onClick={() => choose(2)}>
              2 veces
            </button>
            <button aria-pressed={customMode && options.repeat !== 0} onClick={() => choose("custom")}>
              Otra cantidad
            </button>
            <button aria-pressed={options.repeat === 0} onClick={() => (setCustomMode(false), set({ repeat: 0 }))}>
              <InfinityIcon size={16} aria-hidden="true" />
              Sin fin
            </button>
          </div>
          {customMode && options.repeat !== 0 && (
            <span className="inline-field">
              <label htmlFor={`${id}n`} className="sr-only">
                Número de repeticiones
              </label>
              <input
                id={`${id}n`}
                className="input input-num num"
                type="number"
                min={3}
                max={100000}
                step={1}
                value={customText}
                autoFocus
                onChange={(e) => {
                  setCustomText(e.target.value);
                  const v = parseInt(e.target.value, 10);
                  if (v >= 3) set({ repeat: Math.min(v, 100000) });
                }}
              />
              <span className="hint">veces</span>
            </span>
          )}
        </div>

        {options.repeat !== 1 && (
          <div className="field">
            <label htmlFor={`${id}p`}>Pausa entre repeticiones</label>
            <span className="inline-field">
              <input
                id={`${id}p`}
                className="input input-num num"
                type="number"
                min={0}
                max={3600}
                step={0.5}
                value={options.pause_between}
                onChange={(e) => {
                  const v = parseFloat(e.target.value);
                  if (!isNaN(v)) set({ pause_between: Math.min(Math.max(v, 0), 3600) });
                }}
              />
              <span className="hint">segundos</span>
            </span>
          </div>
        )}

        <div className="field">
          <label htmlFor={`${id}start`}>Espera extra antes de empezar</label>
          <span className="inline-field">
            <input
              id={`${id}start`}
              className="input input-num num"
              type="number"
              min={0}
              max={30}
              step={0.1}
              defaultValue={options.start_delay ?? 0}
              onBlur={(e) => {
                const value = e.currentTarget.valueAsNumber;
                const delay = Number.isFinite(value) ? Math.min(30, Math.max(0, value)) : 0;
                e.currentTarget.value = String(delay);
                if (delay !== (options.start_delay ?? 0)) set({ start_delay: delay });
              }}
            />
            <span className="hint">segundos que se suman a la cuenta atrás</span>
          </span>
        </div>

        <div className="field">
          <span className="field-label" id={`${id}s`}>
            Velocidad
          </span>
          <div className="segmented" role="group" aria-labelledby={`${id}s`}>
            {SPEEDS.map((s) => (
              <button key={s} aria-pressed={options.speed === s} onClick={() => set({ speed: s })}>
                {fmtSpeed(s)}
              </button>
            ))}
          </div>
          {options.speed > 1 && <span className="hint">Más rápido puede fallar si una página tarda en cargar.</span>}
        </div>

        <div className="field">
          <label htmlFor={`${id}m`}>Pantalla</label>
          <select
            id={`${id}m`}
            className="select"
            value={String(options.monitor)}
            onChange={(e) =>
              set(
                e.target.value === "auto"
                  ? { monitor: "auto", only: false }
                  : { monitor: Number(e.target.value), only: options.monitor === "auto" ? true : !!options.only },
              )
            }
          >
            <option value="auto">Todas: cada paso en la pantalla donde se grabó</option>
            {monitors.map((m) => (
              <option key={m.index} value={m.index}>
                Solo la pantalla {m.index + 1}
                {m.primary ? " (principal)" : ""} · {m.width}×{m.height}
              </option>
            ))}
          </select>
          {options.monitor !== "auto" && (
            <div className="segmented seg-stack" role="group" aria-label="Pasos de otras pantallas">
              <button aria-pressed={!!options.only} onClick={() => set({ only: true })}>
                Omitir lo que pasó en otras pantallas
              </button>
              <button aria-pressed={!options.only} onClick={() => set({ only: false })}>
                Traer todo a esta pantalla
              </button>
            </div>
          )}
          <span className="hint">
            {options.monitor === "auto"
              ? "Usa las mismas pantallas que al grabar."
              : options.only
                ? `Solo se repiten los pasos de la pantalla ${options.monitor + 1}; los clics de otras pantallas, y lo que se escribió tras ellos, se saltan.`
                : `Todos los pasos se hacen en la pantalla ${options.monitor + 1}, aunque se grabaran en otra.`}
          </span>
        </div>

        <div className="field">
          <label htmlFor={`${id}c`}>Ajuste de posición</label>
          <select
            id={`${id}c`}
            className="select"
            value={options.coords}
            onChange={(e) => set({ coords: e.target.value as PlayOptions["coords"] })}
          >
            {COORDS.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
          <span className="hint">{coordHelp}</span>
        </div>

        <label className="switch">
          <input type="checkbox" checked={options.moves} onChange={(e) => set({ moves: e.target.checked })} />
          <span className="track" aria-hidden="true" />
          <span>
            <strong style={{ display: "block", fontSize: "var(--fs-md)" }}>Recorrer el camino del ratón</strong>
            <span className="hint">Necesario para menús que se abren al pasar por encima. Si lo apagas, el ratón salta directo a cada clic.</span>
          </span>
        </label>

        {(hasCursorSamples || options.cursor_recovery) && (
          <label className="switch">
            <input
              type="checkbox"
              checked={!!options.cursor_recovery}
              onChange={(e) => set({ cursor_recovery: e.target.checked })}
            />
            <span className="track" aria-hidden="true" />
            <span>
              <strong style={{ display: "block", fontSize: "var(--fs-md)" }}>Recuperar el cursor del vídeo</strong>
              <span className="hint">Estima dónde se hicieron los clics en una grabación con cursor libre.</span>
            </span>
          </label>
        )}
        {(isGame || hasClickVideo || options.ai_clicks) && (
          <AiReturnOptions options={options} set={set} hasAnchor={hasAnchor} anchorUrl={anchorUrl}
            hasCamera={hasCamera && !options.cursor_recovery} isGame={isGame} hasClickVideo={hasClickVideo} />
        )}

        <div className="opt-summary num">
          <Info size={16} aria-hidden="true" />
          <span>
            {totalTime === null ? (
              <>
                Se repetirá hasta que pulses <kbd>{key}</kbd>. Cada vuelta dura unos {seconds(perIteration)}.
              </>
            ) : (
              <>
                Durará unos {seconds(totalTime)}. Puedes pararla cuando quieras con <kbd>{key}</kbd>.
              </>
            )}
          </span>
        </div>
      </fieldset>
    </section>
  );
}

/** Retorno automático al punto de inicio con IA (solo rutinas de juego). */
function AiReturnOptions({
  options,
  set,
  hasCamera,
  isGame,
  hasClickVideo,
  hasAnchor,
  anchorUrl,
}: {
  options: PlayOptions;
  set: (patch: Partial<PlayOptions>) => void;
  hasCamera: boolean;
  isGame: boolean;
  hasClickVideo: boolean;
  hasAnchor: boolean;
  anchorUrl: string | null;
}) {
  const id = useId();
  const [status, setStatus] = useState<AiStatus | null>(null);

  useEffect(() => {
    if ((!options.ai_return && !options.ai_clicks) || status) return;
    api.aiStatus().then(setStatus).catch(() => undefined);
  }, [options.ai_return, options.ai_clicks, status]);

  const chosen = status?.providers.find((p) => p.id === options.ai_provider);

  const noAnchor = "Necesita la captura del punto de inicio, que se guarda al grabar. Vuelve a grabar esta rutina para usarlo.";
  const camOn = hasAnchor && (options.cam_reset ?? true);

  return (
    <div className="ai-return">
      {hasCamera && <label className="switch">
        <input
          type="checkbox"
          checked={camOn}
          disabled={!hasAnchor}
          onChange={(e) => set({ cam_reset: e.target.checked })}
        />
        <span className="track" aria-hidden="true" />
        <span>
          <strong style={{ display: "block", fontSize: "var(--fs-md)" }}>Cámara como al empezar en cada vuelta</strong>
          <span className="hint">
            {hasAnchor
              ? "Antes de cada vuelta, la cámara gira hasta quedar igual que al empezar la grabación. En tu PC, sin IA y en menos de un segundo."
              : noAnchor}
          </span>
        </span>
      </label>}

      {(hasClickVideo || options.ai_clicks) && <label className="switch">
        <input
          type="checkbox"
          checked={!!options.ai_clicks}
          onChange={(e) => set({ ai_clicks: e.target.checked })}
        />
        <span className="track" aria-hidden="true" />
        <span>
          <strong style={{ display: "block", fontSize: "var(--fs-md)" }}>Buscar controles con IA</strong>
          <span className="hint">Compara el clic grabado con la pantalla actual y detiene la rutina si no reconoce el objetivo.</span>
        </span>
      </label>}

      {isGame && <label className="switch">
        <input
          type="checkbox"
          checked={options.ai_return}
          disabled={!hasAnchor}
          onChange={(e) => set({ ai_return: e.target.checked })}
        />
        <span className="track" aria-hidden="true" />
        <span>
          <strong style={{ display: "block", fontSize: "var(--fs-md)" }}>Volver al mismo sitio con IA</strong>
          <span className="hint">
            {hasAnchor
              ? "Si el personaje acaba en otro sitio, la IA lo lleva de vuelta caminando. Solo se consulta cuando hace falta."
              : noAnchor}
          </span>
        </span>
      </label>}

      {(options.ai_return || options.ai_clicks) && (
        <div className="ai-return-body">
          {options.ai_return && anchorUrl && (
            <figure className="anchor-thumb">
              <img src={anchorUrl} alt="Captura del punto de inicio de la rutina" />
              <figcaption>Punto de inicio</figcaption>
            </figure>
          )}
          <div className="field">
            <span className="field-label" id={`${id}p`}>
              Motor de IA
            </span>
            <div className="segmented" role="group" aria-labelledby={`${id}p`}>
              {(
                [
                  ["claude", "Claude Code"],
                  ["gemini", "Gemini"],
                  ["codex", "Codex"],
                ] as [AiProviderId, string][]
              ).map(([v, l]) => (
                <button key={v} type="button" aria-pressed={options.ai_provider === v} onClick={() => set({ ai_provider: v })}>
                  {l}
                </button>
              ))}
            </div>
            {chosen && (
              <span className="hint ai-state" data-ok={chosen.configured}>
                {chosen.configured ? "Listo. " : ""}
                {chosen.detail}{" "}
                {!chosen.configured && (
                  <a href="#/ajustes" onClick={(e) => (e.preventDefault(), go("/ajustes"))}>
                    Conectarlo en Ajustes
                  </a>
                )}
              </span>
            )}
          </div>
          {options.ai_return && <label className="switch">
            <input type="checkbox" checked={options.ai_each} onChange={(e) => set({ ai_each: e.target.checked })} />
            <span className="track" aria-hidden="true" />
            <span>
              <strong style={{ display: "block", fontSize: "var(--fs-md)" }}>Antes de cada vuelta</strong>
              <span className="hint">Si lo apagas, solo vuelve al inicio antes de la primera vuelta.</span>
            </span>
          </label>}
        </div>
      )}
    </div>
  );
}
