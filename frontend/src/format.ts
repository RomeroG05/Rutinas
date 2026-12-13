const num1 = new Intl.NumberFormat("es", { maximumFractionDigits: 1, minimumFractionDigits: 0 });
const num2 = new Intl.NumberFormat("es", { maximumFractionDigits: 2, minimumFractionDigits: 2 });

/** 0,42 s · 12 s · 1 min 05 s */
export function seconds(s: number, precise = false): string {
  if (!isFinite(s) || s < 0) s = 0;
  if (s < 60) return `${precise && s < 10 ? num2.format(s) : num1.format(s)} s`;
  const m = Math.floor(s / 60);
  const r = Math.round(s % 60);
  if (m >= 60) return `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min`;
  return `${m} min ${String(r).padStart(2, "0")} s`;
}

/** Reloj 0:05 / 1:32 para la regla de la línea de tiempo. */
export function clock(s: number): string {
  const m = Math.floor(s / 60);
  return `${m}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
}

const rel = new Intl.RelativeTimeFormat("es", { numeric: "auto" });

export function ago(iso: string | null): string {
  if (!iso) return "nunca";
  const diff = (new Date(iso).getTime() - Date.now()) / 1000;
  const abs = Math.abs(diff);
  if (abs < 60) return "hace un momento";
  if (abs < 3600) return rel.format(Math.round(diff / 60), "minute");
  if (abs < 86400) return rel.format(Math.round(diff / 3600), "hour");
  if (abs < 86400 * 30) return rel.format(Math.round(diff / 86400), "day");
  return new Date(iso).toLocaleDateString("es", { day: "numeric", month: "short", year: "numeric" });
}

export function dateTime(iso: string): string {
  return new Date(iso).toLocaleString("es", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function plural(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

export function repeatLabel(n: number): string {
  if (n === 0) return "sin fin";
  return n === 1 ? "1 vez" : `${n} veces`;
}
