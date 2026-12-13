import type {
  RecordMode,
  AiProviderId,
  AiStatus,
  AppSettings,
  EngineStatus,
  MediaIndex,
  PlayOptions,
  Routine,
  RoutineMedia,
  RoutineSummary,
  Run,
  SecretInfo,
  Step,
  SystemInfo,
  UpdateInfo,
} from "./types";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api/${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", "X-Rutinas": "1", ...(init.headers || {}) },
    });
  } catch {
    throw new ApiError("No hay conexión con Rutinas. ¿Cerraste la ventana del programa?", 0);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(data.error || `Error ${res.status}`, res.status);
  return data as T;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  system: () => request<SystemInfo>("system"),
  status: () => request<EngineStatus>("status"),
  settings: () => request<AppSettings>("settings"),
  saveSettings: (s: Partial<AppSettings>) => request<AppSettings>("settings", { method: "PUT", body: JSON.stringify(s) }),

  routines: () => request<{ routines: RoutineSummary[] }>("routines").then((r) => r.routines),
  routine: (id: number) => request<Routine>(`routines/${id}`),
  createRoutine: (data: { name: string; steps: Step[]; description?: string }) => post<Routine>("routines", data),
  updateRoutine: (id: number, data: Partial<Pick<Routine, "name" | "description" | "steps" | "options">>) =>
    request<Routine>(`routines/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteRoutine: (id: number) => request<{ ok: true }>(`routines/${id}`, { method: "DELETE" }),
  duplicate: (id: number) => post<Routine>(`routines/${id}/duplicate`),
  importRoutine: (data: unknown) => post<Routine>("routines/import", data),
  exportUrl: (id: number) => `/api/routines/${id}/export`,

  runs: (routineId?: number) =>
    request<{ runs: Run[] }>(`runs${routineId ? `?routine=${routineId}` : ""}`).then((r) => r.runs),

  startRecording: (name: string, monitor: number | null, mode: RecordMode) =>
    post<EngineStatus>("record/start", { name, monitor, mode }),
  stopRecording: () => post<EngineStatus>("record/stop"),
  cancelRecording: () => post<EngineStatus>("record/cancel"),
  play: (id: number, options: PlayOptions) => post<EngineStatus>(`routines/${id}/play`, { options, save_options: true }),
  stopPlayback: () => post<EngineStatus>("play/stop"),
  shutdown: () => post<{ ok: true }>("shutdown"),

  // Vídeo de la grabación
  media: (id: number) => request<MediaIndex>(`routines/${id}/media`),
  frameUrl: (id: number, n: number) => `/api/routines/${id}/media/frames/${n}.jpg`,
  anchorUrl: (id: number) => `/api/routines/${id}/media/anchor.jpg`,
  deleteMedia: (id: number) =>
    request<{ ok: true; media: RoutineMedia }>(`routines/${id}/media`, { method: "DELETE" }),
  mediaUsage: () => request<{ bytes: number; videos: number }>("media"),
  deleteAllMedia: () => request<{ bytes: number; videos: number }>("media", { method: "DELETE" }),

  // IA: retorno al punto de inicio
  aiStatus: () => request<AiStatus>("ai/status"),
  saveAiKey: (name: "gemini" | "anthropic", value: string) =>
    request<SecretInfo>(`ai/keys/${name}`, { method: "PUT", body: JSON.stringify({ value }) }),
  deleteAiKey: (name: "gemini" | "anthropic") => request<SecretInfo>(`ai/keys/${name}`, { method: "DELETE" }),
  aiTest: (provider: AiProviderId) => post<{ ok: boolean; message: string }>("ai/test", { provider }),
  updateCheck: () => request<UpdateInfo>("update/check"),
  updateApply: () => post<{ ok: boolean; message: string; restarting: boolean }>("update/apply"),
  aiConnect: (provider: AiProviderId) => post<{ opened: boolean; message: string }>("ai/connect", { provider }),
  pauseHotkeys: (seconds: number) => post<{ ok: true }>("hotkeys/pause", { seconds }),
};
