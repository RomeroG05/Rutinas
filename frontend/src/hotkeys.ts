/** Atajos configurables: «f8», «ctrl+shift+r»… (mismo formato que el servidor). */

const IS_MAC_OR_LINUX = !/Win/i.test(navigator.userAgent);
const MODS = ["ctrl", "alt", "shift", "cmd"] as const;
const MOD_LABEL: Record<string, string> = {
  ctrl: "Ctrl",
  alt: "Alt",
  shift: "Mayús",
  cmd: IS_MAC_OR_LINUX ? "Super" : "Windows",
};
const NAMED: Record<string, string> = {
  pause: "Pausa",
  scroll_lock: "Bloq Despl",
  insert: "Insert",
  home: "Inicio",
  end: "Fin",
  page_up: "RePág",
  page_down: "AvPág",
  space: "Espacio",
};
const CODE_TO_KEY: Record<string, string> = {
  Pause: "pause",
  ScrollLock: "scroll_lock",
  Insert: "insert",
  Home: "home",
  End: "end",
  PageUp: "page_up",
  PageDown: "page_down",
  Space: "space",
};

export function hotkeyLabel(spec: string): string {
  if (!spec) return "";
  return spec
    .split("+")
    .map((p) => MOD_LABEL[p] ?? NAMED[p] ?? p.toUpperCase())
    .join(" + ");
}

/**
 * Convierte una pulsación del navegador en un atajo.
 * null: aún solo hay modificadores pulsados (se sigue esperando).
 * "": tecla que no se puede usar.
 */
export function hotkeyFromEvent(e: KeyboardEvent): string | null {
  if (["Control", "Alt", "Shift", "Meta", "AltGraph", "OS"].includes(e.key)) return null;
  let main = CODE_TO_KEY[e.code] ?? "";
  let m: RegExpMatchArray | null;
  if ((m = e.code.match(/^Key([A-Z])$/))) main = m[1].toLowerCase();
  else if ((m = e.code.match(/^Digit(\d)$/))) main = m[1];
  else if ((m = e.code.match(/^F(\d{1,2})$/))) main = `f${m[1]}`;
  if (!main) return "";
  const mods = MODS.filter((k) => (k === "ctrl" ? e.ctrlKey : k === "alt" ? e.altKey : k === "shift" ? e.shiftKey : e.metaKey));
  return [...mods, main].join("+");
}
