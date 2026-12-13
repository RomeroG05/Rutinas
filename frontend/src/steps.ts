import {
  AppWindow,
  Globe,
  Hand,
  Keyboard,
  MousePointer2,
  MousePointerClick,
  Command,
  ArrowDownUp,
  ArrowDownToLine,
  ArrowUpFromLine,
  Move,
  Timer,
  Type,
  type LucideIcon,
} from "lucide-react";
import type { KeyboardEvent as ReactKeyboardEvent } from "react";
import { seconds } from "./format";
import type { KeyDef, Pos, Step, StepType } from "./types";

export const isWindows = () => (window as unknown as { __rutinasOs?: string }).__rutinasOs !== "linux";

const KEY_LABELS: Record<string, string> = {
  enter: "Enter", tab: "Tab", space: "Espacio", backspace: "Borrar", delete: "Supr", esc: "Esc",
  up: "↑", down: "↓", left: "←", right: "→", home: "Inicio", end: "Fin", page_up: "RePág",
  page_down: "AvPág", insert: "Insert", caps_lock: "Bloq Mayús", print_screen: "Impr Pant",
  ctrl: "Ctrl", alt: "Alt", altgr: "AltGr", alt_gr: "AltGr", shift: "Mayús", menu: "Menú",
  media_play_pause: "Play/Pausa", media_next: "Pista siguiente", media_previous: "Pista anterior",
  media_volume_up: "Subir volumen", media_volume_down: "Bajar volumen", media_volume_mute: "Silenciar",
};

export function keyLabel(k: KeyDef): string {
  if (k.name) {
    if (/^f\d+$/.test(k.name)) return k.name.toUpperCase();
    const base = k.name.replace(/_(l|r)$/, "");
    if (base === "cmd") return isWindows() ? "Windows" : "Super";
    return KEY_LABELS[k.name] ?? KEY_LABELS[base] ?? base.replace(/_/g, " ");
  }
  if (k.char) return k.char.length === 1 && /\p{L}/u.test(k.char) ? k.char.toUpperCase() : k.char;
  return `Tecla ${k.vk ?? "?"}`;
}

export const BUTTON_LABEL = { left: "izquierdo", right: "derecho", middle: "central", x1: "lateral X1", x2: "lateral X2" } as const;

export function monitorLabel(p: Pos): string {
  return `Monitor ${p.m + 1}`;
}

export const STEP_META: Record<StepType, { icon: LucideIcon; lane: 0 | 1 | 2; name: string }> = {
  move: { icon: MousePointer2, lane: 0, name: "Mover el ratón" },
  click: { icon: MousePointerClick, lane: 0, name: "Clic" },
  drag: { icon: Hand, lane: 0, name: "Arrastrar" },
  scroll: { icon: ArrowDownUp, lane: 0, name: "Desplazar" },
  text: { icon: Type, lane: 1, name: "Escribir texto" },
  key: { icon: Keyboard, lane: 1, name: "Pulsar tecla" },
  hotkey: { icon: Command, lane: 1, name: "Atajo de teclado" },
  wait: { icon: Timer, lane: 2, name: "Esperar" },
  open_url: { icon: Globe, lane: 2, name: "Abrir página web" },
  launch: { icon: AppWindow, lane: 2, name: "Abrir programa" },
  key_down: { icon: ArrowDownToLine, lane: 1, name: "Mantener tecla" },
  key_up: { icon: ArrowUpFromLine, lane: 1, name: "Soltar tecla" },
  mouse_down: { icon: ArrowDownToLine, lane: 0, name: "Mantener botón" },
  mouse_up: { icon: ArrowUpFromLine, lane: 0, name: "Soltar botón" },
  wheel: { icon: ArrowDownUp, lane: 0, name: "Rueda del ratón" },
  look: { icon: Move, lane: 0, name: "Mover la cámara" },
};

/** Pasos que se muestran juntos bajo «Mostrar movimientos». */
export const isMotion = (s: Step) => s.type === "move" || s.type === "look";

/**
 * Duración de cada pulsación mantenida (modo juego): id del paso de pulsar → segundos
 * hasta el paso de soltar correspondiente.
 */
export function holdDurations(steps: Step[], speed = 1): Map<string, number> {
  const out = new Map<string, number>();
  const open = new Map<string, { id: string; t: number }>();
  let t = 0;
  const kid = (s: Step) =>
    s.type === "key_down" || s.type === "key_up"
      ? `k:${s.key.name ?? (s.key.char ? s.key.char.toLowerCase() : `vk${s.key.vk}`)}`
      : s.type === "mouse_down" || s.type === "mouse_up"
        ? `b:${s.button}`
        : "";
  for (const s of steps) {
    t += (s.delay || 0) / speed;
    if (s.type === "key_down" || s.type === "mouse_down") open.set(kid(s), { id: s.id, t });
    if (s.type === "key_up" || s.type === "mouse_up") {
      const o = open.get(kid(s));
      if (o) {
        out.set(o.id, t - o.t);
        out.set(s.id, t - o.t);
        open.delete(kid(s));
      }
    }
    if (s.type === "look") t += pathTime(s.path) / speed;
    else t += stepDuration(s, speed) - (s.delay || 0) / speed;
  }
  return out;
}

export const LANES = ["Ratón", "Teclado", "Sistema"];

export function stepTitle(s: Step): string {
  switch (s.type) {
    case "click": {
      const what = s.count === 2 ? "Doble clic" : s.count === 3 ? "Triple clic" : "Clic";
      return s.button === "left" ? what : `${what} ${BUTTON_LABEL[s.button]}`;
    }
    case "key":
      return s.times > 1 ? `Pulsar ${keyLabel(s.key)} ×${s.times}` : `Pulsar ${keyLabel(s.key)}`;
    case "hotkey":
      return s.keys.map(keyLabel).join(" + ") + (s.times > 1 ? ` ×${s.times}` : "");
    case "wait":
      return `Esperar ${seconds(s.seconds)}`;
    case "key_down":
      return `Mantener ${keyLabel(s.key)}`;
    case "key_up":
      return `Soltar ${keyLabel(s.key)}`;
    case "mouse_down":
      return `Mantener botón ${BUTTON_LABEL[s.button]}`;
    case "mouse_up":
      return `Soltar botón ${BUTTON_LABEL[s.button]}`;
    default:
      return STEP_META[s.type].name;
  }
}

export function stepDetail(s: Step): string {
  switch (s.type) {
    case "move": {
      const last = s.path[s.path.length - 1]?.p;
      return last ? `Hasta ${monitorLabel(last)} · ${seconds(pathTime(s.path))}` : "";
    }
    case "click":
      return monitorLabel(s.pos) + (s.hold > 0.6 ? ` · mantenido ${seconds(s.hold)}` : "");
    case "drag":
      return `${monitorLabel(s.path[0].p)} · ${seconds(pathTime(s.path))}`;
    case "scroll": {
      const dir = s.dy < 0 ? "hacia abajo" : s.dy > 0 ? "hacia arriba" : s.dx > 0 ? "a la derecha" : "a la izquierda";
      return `${Math.abs(s.dy || s.dx)} ${Math.abs(s.dy || s.dx) === 1 ? "paso" : "pasos"} ${dir} · ${monitorLabel(s.pos)}`;
    }
    case "text":
      return s.text ? `«${s.text.length > 60 ? s.text.slice(0, 60) + "…" : s.text}»` : "Texto vacío";
    case "key":
    case "hotkey":
      return "Teclado";
    case "wait":
      return "Pausa añadida a mano";
    case "open_url":
      return s.url;
    case "launch":
      return s.command;
    case "key_down":
    case "mouse_down":
      return "Se mantiene pulsada";
    case "key_up":
    case "mouse_up":
      return "";
    case "wheel":
      return `${Math.abs(s.dy || s.dx)} ${Math.abs(s.dy || s.dx) === 1 ? "paso" : "pasos"} ${s.dy < 0 ? "hacia abajo" : s.dy > 0 ? "hacia arriba" : "de lado"}`;
    case "look": {
      const dx = s.path.reduce((a, p) => a + p.dx, 0);
      const dy = s.path.reduce((a, p) => a + p.dy, 0);
      const dir = Math.abs(dx) >= Math.abs(dy) ? (dx >= 0 ? "derecha" : "izquierda") : dy >= 0 ? "abajo" : "arriba";
      return `Hacia la ${dir} · ${seconds(pathTime(s.path))}`.replace("la abajo", "abajo").replace("la arriba", "arriba");
    }
  }
}

const pathTime = (path: { dt: number }[]) => path.reduce((a, p) => a + (p.dt || 0), 0);

/** Igual que engine/compiler.py step_duration. */
export function stepDuration(s: Step, speed = 1): number {
  let d = (s.delay || 0) / speed;
  switch (s.type) {
    case "move":
    case "drag":
    case "look":
      d += pathTime(s.path) / speed;
      break;
    case "click":
      d += (s.hold ?? 0.05) / speed;
      break;
    case "text":
      d += s.chars?.length ? s.chars.reduce((a, c) => a + (c.dt || 0), 0) / speed : s.text.length * 0.03;
      break;
    case "wait":
      d += s.seconds;
      break;
    case "key":
    case "hotkey":
      d += 0.06 * (s.times || 1);
      break;
    case "scroll":
      d += 0.02 * (Math.abs(s.dx) + Math.abs(s.dy));
      break;
  }
  return d;
}

export type Placed = { step: Step; index: number; start: number; length: number; lane: number };

export function placeSteps(steps: Step[], speed = 1): { placed: Placed[]; total: number } {
  let t = 0;
  const placed = steps.map((step, index) => {
    const full = stepDuration(step, speed);
    const delay = (step.delay || 0) / speed;
    const p = { step, index, start: t + delay, length: Math.max(full - delay, 0), lane: STEP_META[step.type].lane };
    t += full;
    return p;
  });
  return { placed, total: t };
}

export function newId(): string {
  return Math.random().toString(16).slice(2, 12);
}

export type InsertableType = "wait" | "open_url" | "launch" | "text" | "key" | "hotkey";

export function makeStep(type: InsertableType): Step {
  const base = { id: newId(), delay: 0.3 };
  switch (type) {
    case "wait":
      return { ...base, type, seconds: 2 };
    case "open_url":
      return { ...base, type, url: "https://www.youtube.com" };
    case "launch":
      return { ...base, type, command: isWindows() ? "notepad" : "gnome-terminal" };
    case "text":
      return { ...base, type, text: "", chars: null };
    case "key":
      return { ...base, type, key: { name: "enter" }, times: 1 };
    case "hotkey":
      return { ...base, type, keys: [{ name: "ctrl" }, { char: "t" }], times: 1 };
  }
}

/** Teclas especiales que se pueden elegir a mano (nombre pynput -> etiqueta). */
export const SPECIAL_KEYS: string[] = [
  "enter", "tab", "esc", "space", "backspace", "delete", "up", "down", "left", "right",
  "home", "end", "page_up", "page_down", "cmd", "alt",
  "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f11", "f12",
  "media_play_pause", "media_next", "media_previous", "media_volume_up", "media_volume_down", "media_volume_mute",
];

/** KeyboardEvent.key -> tecla de pynput, para capturar atajos en el editor. */
export function keyFromBrowser(e: KeyboardEvent | ReactKeyboardEvent): KeyDef | null {
  const map: Record<string, string> = {
    Enter: "enter", Tab: "tab", Escape: "esc", " ": "space", Backspace: "backspace", Delete: "delete",
    ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right", Home: "home", End: "end",
    PageUp: "page_up", PageDown: "page_down", Insert: "insert",
  };
  if (map[e.key]) return { name: map[e.key] };
  if (/^F\d{1,2}$/.test(e.key)) return { name: e.key.toLowerCase() };
  if (["Control", "Alt", "Shift", "Meta", "AltGraph", "OS"].includes(e.key)) return null;
  if (e.code?.startsWith("Key")) return { char: e.code.slice(3).toLowerCase() };
  if (e.code?.startsWith("Digit")) return { char: e.code.slice(5) };
  if (e.key.length === 1) return { char: e.key.toLowerCase() };
  return null;
}
