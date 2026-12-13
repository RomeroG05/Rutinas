import { CircleAlert, CircleCheck, Download, ExternalLink, LoaderCircle, RefreshCw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { UpdateInfo } from "../types";

type Toast = (text: string, tone?: "ok" | "error" | "info") => void;
type Phase = "idle" | "checking" | "confirm" | "applying" | "restarting";

const KIND: Record<string, string> = {
  git: "desde el código (git)",
  windows: "instalada en Windows",
  deb: "instalada con el paquete .deb",
  portable: "versión portable",
  source: "desde el código",
};

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** «Buscar actualizaciones»: compara con GitHub y, si hay algo nuevo, ofrece actualizar. */
export function UpdatePanel({ version, toast }: { version: string; toast: Toast }) {
  const [phase, setPhase] = useState<Phase>("idle");
  const [info, setInfo] = useState<UpdateInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const stop = useRef(false);

  useEffect(
    () => () => {
      stop.current = true;
    },
    [],
  );

  const check = async () => {
    setPhase("checking");
    setError(null);
    try {
      const res = await api.updateCheck();
      setInfo(res);
      if (res.error) setError(res.error);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPhase("idle");
    }
  };

  // Tras actualizar, Rutinas se reinicia: se espera a que vuelva y se recarga la página.
  const waitForRestart = async () => {
    setPhase("restarting");
    const until = Date.now() + 5 * 60_000;
    await new Promise((r) => setTimeout(r, 2500));
    while (!stop.current && Date.now() < until) {
      try {
        const res = await fetch("/api/status", { cache: "no-store" });
        if (res.ok) {
          window.location.reload();
          return;
        }
      } catch {
        /* todavía reiniciándose */
      }
      await new Promise((r) => setTimeout(r, 1500));
    }
    setPhase("idle");
    setError("Rutinas no ha vuelto a abrirse sola. Ábrela de nuevo.");
  };

  const apply = async () => {
    setPhase("applying");
    setError(null);
    try {
      const res = await api.updateApply();
      if (res.restarting) {
        toast(res.message || "Actualizando…", "info");
        await waitForRestart();
      } else {
        setPhase("idle");
      }
    } catch (e) {
      setPhase("idle");
      setError((e as Error).message);
    }
  };

  const busy = phase === "checking" || phase === "applying" || phase === "restarting";
  const isGit = info?.kind === "git";

  return (
    <div className="update">
      <div className="update-head">
        <span>
          <strong className="num">Rutinas {version}</strong>
          {info && <span className="hint"> · {KIND[info.kind] ?? info.kind}</span>}
        </span>
        <button className="btn btn-sm" onClick={check} disabled={busy}>
          {phase === "checking" ? (
            <LoaderCircle size={15} className="spin" aria-hidden="true" />
          ) : (
            <RefreshCw size={15} aria-hidden="true" />
          )}
          {phase === "checking" ? "Buscando…" : "Buscar actualizaciones"}
        </button>
      </div>

      <div aria-live="polite">
        {error && (
          <p className="ai-status" data-state="missing">
            <CircleAlert size={16} aria-hidden="true" />
            <span>{error}</span>
          </p>
        )}

        {info && !info.error && !info.available && phase === "idle" && (
          <p className="ai-status" data-state="ok">
            <CircleCheck size={16} aria-hidden="true" />
            <span>
              {isGit ? `Al día con GitHub (${info.head}).` : "Tienes la última versión."}
              {info.reason && ` ${info.reason}`}
            </span>
          </p>
        )}

        {info?.available && (
          <div className="update-new">
            <p className="update-title">
              {isGit
                ? `Hay ${plural(info.behind ?? 0, "cambio nuevo", "cambios nuevos")} en GitHub`
                : `Hay una versión nueva: Rutinas ${info.latest}`}
            </p>
            {isGit && info.commits && info.commits.length > 0 && (
              <ul className="update-list">
                {info.commits.slice(0, 8).map((c) => (
                  <li key={c.sha}>
                    <span className="num muted">{c.sha}</span> {c.subject}
                  </li>
                ))}
              </ul>
            )}
            {!isGit && info.notes && <p className="hint update-notes">{info.notes.split("\n").slice(0, 6).join(" ")}</p>}

            {phase === "confirm" ? (
              <div className="update-confirm">
                <span>Rutinas se cerrará, se actualizará y se volverá a abrir sola.</span>
                <button className="btn btn-sm btn-rust" onClick={apply}>
                  Actualizar
                </button>
                <button className="btn btn-sm btn-ghost" onClick={() => setPhase("idle")}>
                  Cancelar
                </button>
              </div>
            ) : phase === "applying" ? (
              <p className="ai-wait" role="status">
                <LoaderCircle size={15} className="spin" aria-hidden="true" />{" "}
                {isGit ? "Descargando los cambios…" : "Descargando la nueva versión…"} No cierres esta ventana.
              </p>
            ) : phase === "restarting" ? (
              <p className="ai-wait" role="status">
                <LoaderCircle size={15} className="spin" aria-hidden="true" /> Instalando y reiniciando Rutinas… Esta
                página se recargará sola.
              </p>
            ) : (
              <div className="ai-actions">
                {info.can_apply && (
                  <button className="btn btn-sm btn-rust" onClick={() => setPhase("confirm")}>
                    <Download size={15} aria-hidden="true" />
                    Actualizar ahora
                  </button>
                )}
                {!isGit && info.page && (
                  <a className="btn btn-sm btn-ghost" href={info.page} target="_blank" rel="noreferrer">
                    <ExternalLink size={15} aria-hidden="true" />
                    Ver en GitHub
                  </a>
                )}
              </div>
            )}
            {info.reason && !info.can_apply && <p className="hint">{info.reason}</p>}
          </div>
        )}
      </div>
    </div>
  );
}
