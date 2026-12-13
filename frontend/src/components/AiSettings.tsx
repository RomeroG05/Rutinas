import { CircleCheck, CircleAlert, LoaderCircle, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useId, useState, type ReactNode } from "react";
import { api } from "../api";
import type { AiProviderId, AiProviderStatus, AiStatus, AppSettings, SecretInfo } from "../types";

type Toast = (text: string, tone?: "ok" | "error" | "info") => void;

const SOURCE_LABEL: Record<string, string> = {
  dpapi: "cifrada con tu usuario de Windows",
  keyring: "en el llavero del sistema",
  file: "en tu carpeta de datos, solo legible por ti",
};

function sourceLabel(info: SecretInfo): string {
  if (info.source?.startsWith("env:")) return `en la variable de entorno ${info.source.slice(4)}`;
  return SOURCE_LABEL[info.source ?? ""] ?? "guardada";
}

/** Campo para guardar una clave de API sin volver a mostrarla nunca. */
function KeyField({
  name,
  label,
  info,
  placeholder,
  onChanged,
  toast,
}: {
  name: "gemini" | "anthropic";
  label: string;
  info: SecretInfo;
  placeholder: string;
  onChanged: () => void;
  toast: Toast;
}) {
  const id = useId();
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);

  const save = async () => {
    setBusy(true);
    try {
      await api.saveAiKey(name, value);
      setValue("");
      toast("Clave guardada.", "ok");
      onChanged();
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  };
  const remove = async () => {
    setBusy(true);
    try {
      await api.deleteAiKey(name);
      toast("Clave quitada de Rutinas.", "info");
      onChanged();
    } finally {
      setBusy(false);
    }
  };

  if (info.configured) {
    const fromEnv = info.source?.startsWith("env:");
    return (
      <div className="field">
        <span className="field-label">{label}</span>
        <span className="key-saved num">
          <span>
            ····{info.hint} <span className="hint">· {sourceLabel(info)}</span>
          </span>
          {!fromEnv && (
            <button className="btn btn-sm btn-ghost" onClick={remove} disabled={busy}>
              Quitar
            </button>
          )}
        </span>
      </div>
    );
  }
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <span className="inline-field">
        <input
          id={id}
          className="input"
          type="password"
          autoComplete="off"
          spellCheck={false}
          placeholder={placeholder}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && value.trim() && save()}
        />
        <button className="btn btn-sm" onClick={save} disabled={busy || !value.trim()}>
          Guardar
        </button>
      </span>
    </div>
  );
}

function StatusLine({ p, checking }: { p: AiProviderStatus | undefined; checking: boolean }) {
  if (!p) {
    return (
      <p className="ai-status" data-state="loading">
        <LoaderCircle size={16} className="spin" aria-hidden="true" /> Comprobando…
      </p>
    );
  }
  const state = p.configured ? "ok" : p.available ? "todo" : "missing";
  return (
    <p className="ai-status" data-state={checking ? "loading" : state}>
      {p.configured ? <CircleCheck size={16} aria-hidden="true" /> : <CircleAlert size={16} aria-hidden="true" />}
      <span>
        <strong>{p.configured ? "Listo" : p.available ? "Falta vincular" : "No instalado"}.</strong> {p.detail}
      </span>
    </p>
  );
}

export function AiSettings({
  form,
  save,
  saving,
  toast,
}: {
  form: AppSettings;
  save: (patch: Partial<AppSettings>) => void;
  saving: boolean;
  toast: Toast;
}) {
  const id = useId();
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [checking, setChecking] = useState(false);
  const [testing, setTesting] = useState<AiProviderId | null>(null);
  const [results, setResults] = useState<Partial<Record<AiProviderId, { ok: boolean; message: string }>>>({});
  const [models, setModels] = useState({ claude: form.claude_model, gemini: form.gemini_model });

  const refresh = useCallback(async () => {
    setChecking(true);
    try {
      setStatus(await api.aiStatus());
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setChecking(false);
    }
  }, [toast]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const test = async (pid: AiProviderId) => {
    setTesting(pid);
    setResults((r) => ({ ...r, [pid]: undefined }));
    try {
      const res = await api.aiTest(pid);
      setResults((r) => ({ ...r, [pid]: res }));
    } catch (e) {
      setResults((r) => ({ ...r, [pid]: { ok: false, message: (e as Error).message } }));
    } finally {
      setTesting(null);
    }
  };

  const provider = (pid: AiProviderId) => status?.providers.find((p) => p.id === pid);

  const block = (pid: AiProviderId, title: string, body: ReactNode) => (
    <div className="ai-provider" key={pid}>
      <div className="ai-provider-head">
        <h3>{title}</h3>
        <button className="btn btn-sm btn-ghost" onClick={() => test(pid)} disabled={testing !== null || !provider(pid)?.configured}>
          {testing === pid ? <LoaderCircle size={15} className="spin" aria-hidden="true" /> : null}
          Probar conexión
        </button>
      </div>
      <StatusLine p={provider(pid)} checking={checking} />
      {results[pid] && (
        <p className="ai-status" data-state={results[pid]!.ok ? "ok" : "missing"} role="status">
          {results[pid]!.ok ? <CircleCheck size={16} aria-hidden="true" /> : <CircleAlert size={16} aria-hidden="true" />}
          <span>{results[pid]!.message}</span>
        </p>
      )}
      {body}
    </div>
  );

  const modelField = (pid: AiProviderId, label: string, hint: string, placeholder: string) => (
    <div className="field">
      <label htmlFor={`${id}${pid}m`}>{label}</label>
      <input
        id={`${id}${pid}m`}
        className="input"
        spellCheck={false}
        placeholder={placeholder}
        value={models[pid]}
        disabled={saving}
        onChange={(e) => setModels({ ...models, [pid]: e.target.value })}
        onBlur={() => {
          const v = models[pid].trim();
          if (v !== (pid === "claude" ? form.claude_model : form.gemini_model)) {
            save(pid === "claude" ? { claude_model: v } : { gemini_model: v });
          }
        }}
      />
      <span className="hint">{hint}</span>
    </div>
  );

  return (
    <section className="panel" aria-labelledby={`${id}t`}>
      <div className="panel-head">
        <h2 id={`${id}t`}>Volver al inicio con IA</h2>
        <button className="icon-btn" onClick={refresh} disabled={checking} aria-label="Volver a comprobar" title="Volver a comprobar">
          <RefreshCw size={16} className={checking ? "spin" : undefined} />
        </button>
      </div>
      <div className="panel-body">
        <p className="hint">
          Opcional, para rutinas de juegos. Antes de repetir, la IA compara la pantalla con cómo empezó la grabación y
          mueve al personaje y la cámara hasta el mismo sitio. En cada intento se envían al motor elegido dos capturas
          del monitor del juego; nada más.
        </p>

        {block(
          "claude",
          "Claude Code",
          <>
            {provider("claude") && !provider("claude")!.available && (
              <p className="hint">
                Instálalo desde claude.com/claude-code, abre una terminal, escribe <kbd>claude</kbd> e inicia sesión.
                Después pulsa «Volver a comprobar».
              </p>
            )}
            {modelField("claude", "Modelo", "Vacío: el que use Claude Code. También puedes escribir sonnet u opus.", "predeterminado")}
            {status && (
              <KeyField
                name="anthropic"
                label="Clave de API de Anthropic (opcional)"
                info={status.keys.anthropic}
                placeholder="sk-ant-…"
                onChanged={refresh}
                toast={toast}
              />
            )}
          </>,
        )}

        {block(
          "gemini",
          "Gemini",
          <>
            {status && (
              <KeyField
                name="gemini"
                label="Clave de API de Gemini"
                info={status.keys.gemini}
                placeholder="Pega aquí tu clave (AIza…)"
                onChanged={refresh}
                toast={toast}
              />
            )}
            <p className="hint">
              Créala gratis en <span className="num">aistudio.google.com/apikey</span>. La clave no se vuelve a mostrar.
            </p>
            {modelField("gemini", "Modelo", "Un modelo de Gemini que acepte imágenes.", "gemini-2.5-flash")}
          </>,
        )}

        <div className="ai-limits">
          <div className="field">
            <label htmlFor={`${id}a`}>Intentos como máximo</label>
            <input
              id={`${id}a`}
              className="input input-num num"
              type="number"
              min={1}
              max={30}
              defaultValue={form.ai_max_attempts}
              onBlur={(e) => save({ ai_max_attempts: Math.min(Math.max(Number(e.target.value) || 8, 1), 30) })}
            />
          </div>
          <div className="field">
            <label htmlFor={`${id}s`}>Tiempo máximo</label>
            <span className="inline-field">
              <input
                id={`${id}s`}
                className="input input-num num"
                type="number"
                min={20}
                max={900}
                defaultValue={form.ai_timeout}
                onBlur={(e) => save({ ai_timeout: Math.min(Math.max(Number(e.target.value) || 120, 20), 900) })}
              />
              <span className="hint">segundos</span>
            </span>
          </div>
        </div>
        <p className="hint">
          Si no lo consigue a tiempo, la rutina se reproduce igual y te avisa al terminar.{" "}
          <kbd>{form.labels.abort_play_key}</kbd> lo detiene en cualquier momento.
        </p>
      </div>
    </section>
  );
}
