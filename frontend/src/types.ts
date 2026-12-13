export type Pos = { x: number; y: number; m: number; rx: number; ry: number };
export type KeyDef = { name?: string; char?: string; vk?: number; dead?: boolean };
export type PathPoint = { p: Pos; dt: number };
export type Button = "left" | "right" | "middle";

type Base = { id: string; delay: number; note?: string };

export type Step = Base &
  (
    | { type: "move"; path: PathPoint[] }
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
    | { type: "mouse_down"; button: Button }
    | { type: "mouse_up"; button: Button }
    | { type: "wheel"; dx: number; dy: number }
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

export type Routine = RoutineSummary & { steps: Step[]; screens: Monitor[] };

export type Warning = { level: "error" | "warning"; code: string; title: string; text: string };

export type AppSettings = {
  start_record_key: string; // "" = sin atajo
  stop_record_key: string;
  abort_play_key: string;
  countdown: number;
  sounds: boolean;
  record_monitor: number | null;
  record_mode: "normal" | "game";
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
  record?: { name: string; events: number; elapsed: number; monitor: number | null; mode: "normal" | "game" };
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
    phase?: "step" | "pause";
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
