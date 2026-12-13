import { Circle, History, Library, MonitorSmartphone, Settings } from "lucide-react";
import type { Route } from "../hooks";

function Mark() {
  return (
    <svg width="28" height="28" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="7" fill="#d9c7a3" />
      <rect x="5" y="9" width="22" height="14" rx="2" fill="#f1e7d0" />
      <rect x="8" y="12" width="7" height="3" rx="1.5" fill="#2a1f1a" />
      <circle cx="19" cy="13.5" r="1.5" fill="#2a1f1a" />
      <rect x="11" y="17" width="10" height="3" rx="1.5" fill="#2a1f1a" />
      <rect x="21" y="7" width="2" height="18" rx="1" fill="#b4442c" />
    </svg>
  );
}

const LINKS = [
  { href: "#/", page: "library", label: "Mis rutinas", icon: Library },
  { href: "#/historial", page: "history", label: "Historial", icon: History },
  { href: "#/pantallas", page: "screens", label: "Pantallas", icon: MonitorSmartphone },
  { href: "#/ajustes", page: "settings", label: "Ajustes", icon: Settings },
] as const;

export function Header({
  route,
  canRecord,
  onRecord,
  recordHint,
}: {
  route: Route;
  canRecord: boolean;
  onRecord: () => void;
  recordHint: string;
}) {
  return (
    <header className="topbar">
      <a className="brand" href="#/">
        <Mark />
        Rutinas
      </a>
      <nav className="nav" aria-label="Secciones">
        {LINKS.map(({ href, page, label, icon: Icon }) => (
          <a key={page} href={href} aria-current={route.page === page ? "page" : undefined}>
            <Icon size={17} aria-hidden="true" />
            <span className="label">{label}</span>
          </a>
        ))}
      </nav>
      <div className="spacer" />
      <button className="btn btn-rust" onClick={onRecord} disabled={!canRecord} title={recordHint || undefined}>
        <Circle size={14} fill="currentColor" aria-hidden="true" />
        <span className="rec-long">Grabar nueva rutina</span>
        <span className="rec-short">Grabar</span>
      </button>
    </header>
  );
}
