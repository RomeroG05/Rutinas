export type Pos = { x: number; y: number; m: number; rx: number; ry: number };
export type KeyDef = { name?: string; char?: string; vk?: number; dead?: boolean };
export type PathPoint = { p: Pos; dt: number };
export type Button = "left" | "right" | "middle" | "x1" | "x2";
export type RecordMode = "normal" | "game" | "cursor";

/** rt: segundo de la grabación en que ocurrió el paso (sincroniza con el vídeo). */
type Base = { id: string; delay: number; note?: string; rt?: number };

export type Step = Base &
  (
    | { type: "move"; path: PathPoint[]; timed?: true }
    | { type: "click"; button: Button; pos: Pos; count: number; hold: number }
    | { type: "drag"; button: Button; path: PathPoint[] }
    | { type: "scroll"; pos: Pos; dx: number; dy: number }
    | { type: "text"; text: string; chars?: { k: KeyDef; mods: string[]; dt: number }[] | null }
    | { type: "key"; key: KeyDef; times: number }
    | { type: "hotkey"; keys: KeyDef[]; times: number }
    | { type: "wait"; seconds: number }
    | { type: "open_url"; url: string }
    | { type: "launch"; command: string }
    // Modo juego: pulsaciones con su duración exacta y cámara en relativo
    | { type: "key_down"; key: KeyDef }
    | { type: "key_up"; key: KeyDef }
    | { type: "mouse_down"; button: Button; pos?: Pos }
    | { type: "mouse_up"; button: Button; pos?: Pos }
    | { type: "wheel"; dx: number; dy: number; pos?: Pos }
    | { type: "look"; path: { dx: number; dy: number; dt: number }[] }
  );

export type StepType = Step["type"];

export type Monitor = {
  x: number;
  y: number;
  width: number;
  height: number;
  primary: boolean;
  name?: string;
  index: number;
  scale?: number;
};

export type PlayOptions = {
  repeat: number; // 0 = sin fin
  speed: number;
  monitor: "auto" | number;
  only: boolean; // con un monitor elegido: omitir los pasos de los demás
  coords: "auto" | "smart" | "proportional" | "absolute";
  moves: boolean;
  pause_between: number;
  start_delay: number;
  cam_reset: boolean; // juegos: cámara como al empezar antes de cada vuelta (local, sin IA)
  cursor_recovery: boolean;
  ai_return: boolean; // volver al mismo sitio con IA antes de repetir
  ai_clicks: boolean;
  ai_each: boolean; // antes de cada vuelta (si no, solo antes de la primera)
  ai_provider: AiProviderId;
};

export type AiProviderId = "claude" | "gemini" | "codex";

export type RoutineMedia = { video: boolean; frames: number; duration: number; bytes: number; anchor: boolean };

/** Índice del vídeo de una grabación: un valor por fotograma en cada lista. */
export type MediaIndex = {
  region: [number, number, number, number];
  width: number;
  height: number;
  fps: number;
  bytes: number;
  truncated: boolean;
  t: number[];
  x: number[];
  y: number[];
  keys: string[];
  buttons: string[];
};

export type AiProviderStatus = {
  id: AiProviderId;
  label: string;
  available: boolean;
  configured: boolean;
  detail: string;
  auth: string;
  version?: string;
  model?: string;
  /** Aplicación con la que se conecta: «Claude Code» o «Antigravity». */
  app?: string;
  install_url?: string;
  can_connect?: boolean;
  account?: string;
  plan?: string;
  models?: { id: string; name: string }[];
};

export type SecretInfo = { configured: boolean; source: string | null; hint: string };

export type AiStatus = {
  providers: AiProviderStatus[];
  keys: { gemini: SecretInfo; anthropic: SecretInfo };
  default: AiProviderId;
};

export type UpdateInfo = {
  kind: "git" | "windows" | "deb" | "portable" | "source";
  current: string;
  available?: boolean;
  can_apply?: boolean;
  reason?: string;
  error?: string;
  // git
  behind?: number;
  head?: string;
  commits?: { sha: string; subject: string; date: string }[];
  // versiones publicadas
  latest?: string;
  notes?: string;
  page?: string;
};

export type RoutineSummary = {
  id: number;
  name: string;
  description: string;
  step_count: number;
  duration: number;
  screen_count: number;
  platform: string;
  options: PlayOptions;
  play_count: number;
  last_played_at: string | null;
  created_at: string;
  updated_at: string;
  timeline: [number, number, number][];
};

export type Routine = RoutineSummary & { steps: Step[]; screens: Monitor[]; media?: RoutineMedia };

export type Warning = { level: "error" | "warning"; code: string; title: string; text: string };

export type AppSettings = {
  start_record_key: string; // "" = sin atajo
  stop_record_key: string;
  abort_play_key: string;
  countdown: number;
  sounds: boolean;
  record_monitor: number | null;
  record_mode: RecordMode;
  video_quality: "off" | "low" | "medium" | "high";
  ai_provider: AiProviderId;
  claude_model: string;
  gemini_model: string;
  gemini_app_model: string;
  ai_max_attempts: number;
  ai_timeout: number;
  labels: { start_record_key: string; stop_record_key: string; abort_play_key: string };
};

export type SystemInfo = {
  os: string;
  os_label: string;
  display_server: string | null;
  engine_ready: boolean;
  python: string;
  warnings: Warning[];
  monitors: Monitor[];
  settings: AppSettings;
  version: string;
  installed: boolean;
  input: { method: "sendinput" | "uinput" | "xtest" | "none"; uinput: { available: boolean; writable: boolean } | null };
};

export type EngineResult = {
  kind: "record" | "play";
  status: "saved" | "empty" | "cancelled" | "error" | "completed" | "stopped";
  message: string;
  routine_id?: number;
  iterations?: number;
  seq: number;
};

export type EngineStatus = {
  state: "idle" | "countdown" | "recording" | "saving" | "playing";
  mode: "record" | "play" | null;
  countdown: number;
  last_result: EngineResult | null;
  record?: { name: string; events: number; elapsed: number; monitor: number | null; mode: RecordMode; video?: boolean };
  play?: {
    routine_id: number;
    routine_name: string;
    options: PlayOptions;
    elapsed: number;
    iteration_length: number;
    iteration?: number;
    step_index?: number;
    step_total?: number;
    step_offset?: number;
    step_started?: number;
    phase?: "step" | "pause" | "realign" | "click_check";
    realign?: {
      attempt: number;
      max: number;
      provider: string;
      state: "thinking" | "moving" | "aligned" | "gave_up" | "timeout" | "error" | "cancelled";
      message: string;
    };
  };
};

export type Run = {
  id: number;
  routine_id: number;
  routine_name: string;
  started_at: string;
  finished_at: string | null;
  status: "running" | "completed" | "stopped" | "error";
  iterations: number;
  options: PlayOptions;
  error: string;
};
