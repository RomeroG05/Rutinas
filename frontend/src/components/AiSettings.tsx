import { CircleAlert, CircleCheck, Download, Link2, LoaderCircle, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";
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

const PLAN: Record<string, string> = { pro: "Pro", max: "Max", team: "Team", enterprise: "Enterprise", free: "Gratis" };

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

type Result = { ok: boolean; message: string };

/** Tarjeta de un motor: estado, «Conectar» con su aplicación, prueba y modelo. */
function ProviderCard({
  pid,
  title,
  p,
  checking,
  waiting,
  onConnect,
  onCancelWait,
  onRefresh,
  modelControl,
  advanced,
}: {
  pid: AiProviderId;
  title: string;
  p: AiProviderStatus | undefined;
  checking: boolean;
  waiting: boolean;
  onConnect: () => void;
  onCancelWait: () => void;
  onRefresh: () => void;
  modelControl: ReactNode;
  advanced: ReactNode;
}) {
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const app = p?.app ?? (pid === "claude" ? "Claude Code" : "Antigravity");

  const test = async () => {
    setTesting(true);
    setResult(null);
    try {
      setResult(await api.aiTest(pid));
    } catch (e) {
      setResult({ ok: false, message: (e as Error).message });
    } finally {
      setTesting(false);
    }
  };

  const state = !p ? "loading" : p.configured ? "ok" : p.available ? "todo" : "missing";
  const viaKey = p?.auth === "api_key";

  return (
    <div className="ai-provider">
      <div className="ai-provider-head">
        <div>
          <h3>{title}</h3>
          <span className="hint">con la aplicación {app}</span>
        </div>
        <span className="ai-pill" data-state={waiting ? "loading" : state}>
          {waiting || !p ? (
            <LoaderCircle size={14} className="spin" aria-hidden="true" />
          ) : p.configured ? (
            <CircleCheck size={14} aria-hidden="true" />
          ) : (
            <CircleAlert size={14} aria-hidden="true" />
          )}
          {waiting ? "Esperando…" : !p ? "Comprobando" : p.configured ? "Conectado" : p.available ? "Sin conectar" : "No instalado"}
        </span>
      </div>

      {p && (
        <p className="ai-detail">
          {p.detail}
          {p.account && (
            <span className="num">
              {" "}
              Cuenta: <strong>{p.account}</strong>
              {p.plan ? ` · ${PLAN[p.plan] ?? p.plan}` : ""}
            </span>
          )}
        </p>
      )}

      {waiting && (
        <p className="ai-wait" role="status">
          Se abrió una ventana de {app}. Inicia sesión en el navegador con tu cuenta; esto se actualizará solo.{" "}
          <button className="link-btn" onClick={onCancelWait}>
            Dejar de esperar
          </button>
        </p>
      )}

      <div className="ai-actions">
        {p && !p.available && p.install_url && (
          <>
            <a className="btn btn-sm btn-rust" href={p.install_url} target="_blank" rel="noreferrer">
              <Download size={15} aria-hidden="true" />
              Descargar {app}
            </a>
            <button className="btn btn-sm btn-ghost" onClick={onRefresh} disabled={checking}>
              Ya lo instalé
            </button>
          </>
        )}
        {p && p.available && (!p.configured || viaKey) && p.can_connect && (
          <button className="btn btn-sm btn-rust" onClick={onConnect} disabled={waiting}>
            <Link2 size={15} aria-hidden="true" />
            Conectar con {app}
          </button>
        )}
        {p?.configured && (
          <button className="btn btn-sm" onClick={test} disabled={testing}>
            {testing && <LoaderCircle size={15} className="spin" aria-hidden="true" />}
            {testing ? "Probando…" : "Probar conexión"}
          </button>
        )}
        {p?.configured && !viaKey && pid === "claude" && (
          <button className="btn btn-sm btn-ghost" onClick={onConnect} disabled={waiting}>
            Cambiar de cuenta
          </button>
        )}
      </div>

      {result && (
        <p className="ai-status" data-state={result.ok ? "ok" : "missing"} role="status">
          {result.ok ? <CircleCheck size={16} aria-hidden="true" /> : <CircleAlert size={16} aria-hidden="true" />}
          <span>{result.message}</span>
        </p>
      )}

      {p?.available && modelControl}

      <details className="ai-advanced">
        <summary>Usar una clave de API en su lugar</summary>
        <div className="ai-advanced-body">{advanced}</div>
      </details>
    </div>
  );
}

const CLAUDE_MODELS = [
  { id: "", name: "El de Claude Code (recomendado)" },
  { id: "haiku", name: "Haiku · el más rápido" },
  { id: "sonnet", name: "Sonnet" },
  { id: "opus", name: "Opus · el más preciso" },
];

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
  const [waiting, setWaiting] = useState<AiProviderId | null>(null);
  const [apiModel, setApiModel] = useState(form.gemini_model);
  const waitUntil = useRef(0);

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

  // Tras «Conectar», comprobar cada 3 s hasta que haya sesión (máximo 4 minutos).
  useEffect(() => {
    if (!waiting) return;
    let busy = false;
    const timer = window.setInterval(async () => {
      if (busy) return;
      if (Date.now() > waitUntil.current) {
        setWaiting(null);
        return;
      }
      busy = true;
      const s = await api.aiStatus().catch(() => null);
      busy = false;
      if (!s) return;
      setStatus(s);
      const p = s.providers.find((x) => x.id === waiting);
      if (p?.configured && p.auth !== "api_key") {
        setWaiting(null);
        toast(`${p.label} conectado.`, "ok");
      }
    }, 3000);
    return () => window.clearInterval(timer);
  }, [waiting, toast]);

  const connect = async (pid: AiProviderId) => {
    try {
      const res = await api.aiConnect(pid);
      if (res.opened) {
        waitUntil.current = Date.now() + 4 * 60_000;
        setWaiting(pid);
      } else {
        toast(res.message, "error");
      }
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const provider = (pid: AiProviderId) => status?.providers.find((p) => p.id === pid);
  const gem = provider("gemini");
  const gemModels = [{ id: "", name: "El más rápido (recomendado)" }, ...(gem?.models ?? [])];

  const select = (pid: AiProviderId, value: string, options: { id: string; name: string }[], onChange: (v: string) => void) => (
    <div className="field">
      <label htmlFor={`${id}${pid}m`}>Modelo</label>
      <select id={`${id}${pid}m`} className="select" value={value} disabled={saving} onChange={(e) => onChange(e.target.value)}>
        {options.map((m) => (
          <option key={m.id} value={m.id}>
            {m.name}
          </option>
        ))}
        {value && !options.some((m) => m.id === value) && <option value={value}>{value}</option>}
      </select>
      <span className="hint">Un modelo rápido tarda menos en cada intento; uno preciso acierta más en escenas difíciles.</span>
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
          mueve al personaje y la cámara hasta el mismo sitio. Se conecta con tu cuenta a través de la aplicación de cada
          servicio, sin claves. En cada intento solo se envían dos capturas del monitor del juego.
        </p>

        <ProviderCard
          pid="claude"
          title="Claude"
          p={provider("claude")}
          checking={checking}
          waiting={waiting === "claude"}
          onConnect={() => connect("claude")}
          onCancelWait={() => setWaiting(null)}
          onRefresh={refresh}
          modelControl={select("claude", form.claude_model, CLAUDE_MODELS, (v) => save({ claude_model: v }))}
          advanced={
            status && (
              <>
                <KeyField
                  name="anthropic"
                  label="Clave de API de Anthropic"
                  info={status.keys.anthropic}
                  placeholder="sk-ant-…"
                  onChanged={refresh}
                  toast={toast}
                />
                <p className="hint">
                  Solo si prefieres pagar por uso desde la consola de Anthropic. Si la guardas, se usa en lugar de tu
                  cuenta.
                </p>
              </>
            )
          }
        />

        <ProviderCard
          pid="gemini"
          title="Gemini"
          p={gem}
          checking={checking}
          waiting={waiting === "gemini"}
          onConnect={() => connect("gemini")}
          onCancelWait={() => setWaiting(null)}
          onRefresh={refresh}
          modelControl={
            gem?.configured && gem.auth !== "api_key"
              ? select("gemini", form.gemini_app_model, gemModels, (v) => save({ gemini_app_model: v }))
              : null
          }
          advanced={
            status && (
              <>
                <KeyField
                  name="gemini"
                  label="Clave de API de Gemini"
                  info={status.keys.gemini}
                  placeholder="AIza…"
                  onChanged={refresh}
                  toast={toast}
                />
                <div className="field">
                  <label htmlFor={`${id}gk`}>Modelo con clave de API</label>
                  <input
                    id={`${id}gk`}
                    className="input"
                    spellCheck={false}
                    value={apiModel}
                    disabled={saving}
                    onChange={(e) => setApiModel(e.target.value)}
                    onBlur={() => apiModel.trim() !== form.gemini_model && save({ gemini_model: apiModel.trim() })}
                  />
                </div>
                <p className="hint">Solo se usa si Antigravity no tiene sesión. Se crea en aistudio.google.com/apikey.</p>
              </>
            )
          }
        />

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
