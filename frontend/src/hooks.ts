import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import type { EngineStatus } from "./types";

export type Route =
  | { page: "library"; id: number | null }
  | { page: "history" }
  | { page: "screens" }
  | { page: "settings" };

function parse(hash: string): Route {
  const h = hash.replace(/^#\/?/, "");
  if (h.startsWith("historial")) return { page: "history" };
  if (h.startsWith("pantallas")) return { page: "screens" };
  if (h.startsWith("ajustes")) return { page: "settings" };
  const m = h.match(/^r\/(\d+)/);
  return { page: "library", id: m ? Number(m[1]) : null };
}

export function useRoute(): Route {
  const [route, setRoute] = useState(() => parse(location.hash));
  useEffect(() => {
    const on = () => setRoute(parse(location.hash));
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return route;
}

export const go = (path: string) => {
  location.hash = path;
};

/** Consulta el estado del motor: rápido mientras graba o reproduce, lento en reposo. */
export function useEngineStatus() {
  const [status, setStatus] = useState<EngineStatus | null>(null);
  const [offline, setOffline] = useState(false);
  const timer = useRef<number>(0);

  const refresh = useCallback(async () => {
    try {
      const s = await api.status();
      setStatus(s);
      setOffline(false);
      return s;
    } catch {
      setOffline(true);
      return null;
    }
  }, []);

  useEffect(() => {
    let alive = true;
    const loop = async () => {
      const s = await refresh();
      if (!alive) return;
      const busy = s && s.mode !== null;
      timer.current = window.setTimeout(loop, busy ? 300 : document.hidden ? 2500 : 1200);
    };
    loop();
    return () => {
      alive = false;
      clearTimeout(timer.current);
    };
  }, [refresh]);

  return { status, offline, refresh, setStatus };
}

export type Toast = { id: number; tone: "ok" | "error" | "info"; text: string };

export function useToasts() {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const dismiss = useCallback((id: number) => setToasts((t) => t.filter((x) => x.id !== id)), []);
  const push = useCallback(
    (text: string, tone: Toast["tone"] = "info") => {
      const id = Date.now() + Math.random();
      setToasts((t) => [...t.slice(-3), { id, tone, text }]);
      window.setTimeout(() => dismiss(id), tone === "error" ? 9000 : 5000);
    },
    [dismiss],
  );
  return { toasts, push, dismiss };
}

export function useDebounced<T extends unknown[]>(fn: (...args: T) => void, ms: number) {
  const t = useRef<number>(0);
  const f = useRef(fn);
  f.current = fn;
  return useCallback(
    (...args: T) => {
      clearTimeout(t.current);
      t.current = window.setTimeout(() => f.current(...args), ms);
    },
    [ms],
  );
}
