import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { Header } from "./components/Header";
import { Library } from "./components/Library";
import { HistoryPage } from "./components/HistoryPage";
import { ScreensPage } from "./components/ScreensPage";
import { SettingsPage } from "./components/SettingsPage";
import { RecordDialog } from "./components/RecordDialog";
import { RecordOverlay } from "./components/RecordOverlay";
import { PlayBar } from "./components/PlayBar";
import { Toasts } from "./components/Toasts";
import { Notices } from "./components/Notices";
import { go, useEngineStatus, useRoute, useToasts } from "./hooks";
import type { RoutineSummary, SystemInfo, AppSettings, RecordMode } from "./types";

export default function App() {
  const route = useRoute();
  const { status, offline, refresh, setStatus } = useEngineStatus();
  const { toasts, push, dismiss } = useToasts();
  const [system, setSystem] = useState<SystemInfo | null>(null);
  const [routines, setRoutines] = useState<RoutineSummary[] | null>(null);
  const [recordOpen, setRecordOpen] = useState(false);
  const [dataVersion, setDataVersion] = useState(0);
  const [closed, setClosed] = useState(false);
  const lastSeq = useRef<number | null>(null);

  const loadSystem = useCallback(async () => {
    try {
      const s = await api.system();
      (window as unknown as { __rutinasOs?: string }).__rutinasOs = s.os;
      setSystem(s);
    } catch (e) {
      push((e as Error).message, "error");
    }
  }, [push]);

  const loadRoutines = useCallback(async () => {
    try {
      setRoutines(await api.routines());
    } catch (e) {
      push((e as Error).message, "error");
    }
  }, [push]);

  useEffect(() => {
    loadSystem();
    loadRoutines();
  }, [loadSystem, loadRoutines]);

  // Reacciona a los resultados del motor (grabación guardada, reproducción terminada...).
  useEffect(() => {
    const r = status?.last_result;
    if (!status) return;
    if (lastSeq.current === null) {
      lastSeq.current = r?.seq ?? 0;
      return;
    }
    if (!r || r.seq <= lastSeq.current) return;
    lastSeq.current = r.seq;
    const tone = r.status === "error" || r.status === "empty" ? "error" : r.status === "cancelled" || r.status === "stopped" ? "info" : "ok";
    push(r.message, tone);
    loadRoutines();
    setDataVersion((v) => v + 1);
    if (r.kind === "record" && r.status === "saved" && r.routine_id) go(`/r/${r.routine_id}`);
  }, [status, push, loadRoutines]);

  const busy = !!status && status.mode !== null;
  const engineReady = !!system?.engine_ready;
  const keys: AppSettings = system?.settings ?? {
    start_record_key: "f8",
    stop_record_key: "f9",
    abort_play_key: "f10",
    countdown: 3,
    sounds: true,
    record_monitor: null,
    record_mode: "normal",
    video_quality: "medium",
    ai_provider: "claude",
    claude_model: "",
    gemini_model: "gemini-2.5-flash",
    gemini_app_model: "",
    ai_max_attempts: 8,
    ai_timeout: 120,
    labels: { start_record_key: "F8", stop_record_key: "F9", abort_play_key: "F10" },
  };

  const startRecording = async (name: string, monitor: number | null, mode: RecordMode) => {
    try {
      setStatus(await api.startRecording(name, monitor, mode));
      setSystem((s) => s && { ...s, settings: { ...s.settings, record_monitor: monitor, record_mode: mode } });
      setRecordOpen(false);
    } catch (e) {
      push((e as Error).message, "error");
    }
  };

  const quit = async () => {
    try {
      await api.shutdown();
      setClosed(true);
    } catch (e) {
      push((e as Error).message, "error");
    }
  };

  if (closed) {
    return (
      <main className="closed-screen">
        <div className="closed-card">
          <h1>Rutinas se ha cerrado</h1>
          <p>Tus rutinas están guardadas. Ya puedes cerrar esta pestaña.</p>
          <p className="hint">Para volver a usarla, abre «Rutinas» desde el menú de inicio, el menú de aplicaciones o el acceso directo del escritorio.</p>
        </div>
      </main>
    );
  }

  const nextName = () => {
    const n = (routines?.length ?? 0) + 1;
    return `Rutina ${n}`;
  };

  return (
    <div className="app">
      <Header
        route={route}
        canRecord={engineReady && !busy}
        onRecord={() => setRecordOpen(true)}
        recordHint={!engineReady ? "El motor no está disponible en esta sesión" : busy ? "Espera a que termine la acción en curso" : ""}
        onQuit={quit}
        startKey={keys.labels.start_record_key}
      />
      {status?.mode === "play" && <PlayBar status={status} stopKey={keys.labels.abort_play_key} onStop={() => api.stopPlayback().then(refresh)} />}
      <main className="main" id="contenido">
        <Notices system={system} offline={offline} />
        {route.page === "library" && (
          <Library
            routines={routines}
            selectedId={route.id}
            status={status}
            system={system}
            dataVersion={dataVersion}
            canPlay={engineReady && !busy}
            onChanged={loadRoutines}
            onRecord={() => setRecordOpen(true)}
            canRecord={engineReady && !busy}
            toast={push}
            refreshStatus={refresh}
          />
        )}
        {route.page === "history" && <HistoryPage version={dataVersion} />}
        {route.page === "screens" && <ScreensPage system={system} onRefresh={loadSystem} />}
        {route.page === "settings" && <SettingsPage system={system} onSaved={loadSystem} toast={push} />}
      </main>
      <RecordDialog
        open={recordOpen}
        defaultName={nextName()}
        settings={keys}
        monitors={system?.monitors ?? []}
        onCancel={() => setRecordOpen(false)}
        onStart={startRecording}
      />
      {status?.mode === "record" && (
        <RecordOverlay
          status={status}
          stopKey={keys.labels.stop_record_key}
          onStop={() => api.stopRecording().then(refresh)}
          onCancel={() => api.cancelRecording().then(refresh)}
        />
      )}
      <Toasts toasts={toasts} onDismiss={dismiss} />
    </div>
  );
}
