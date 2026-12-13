import { Circle, History, Library, MonitorSmartphone, Power, Settings } from "lucide-react";
import { useEffect, useRef, useState } from "react";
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
  onQuit,
  startKey,
}: {
  startKey: string;
  route: Route;
  canRecord: boolean;
  onRecord: () => void;
  recordHint: string;
  onQuit: () => void;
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
      <button
        className="btn btn-rust"
        onClick={onRecord}
        disabled={!canRecord}
        title={recordHint || (startKey ? `También con ${startKey} desde cualquier programa` : undefined)}
        aria-keyshortcuts={startKey ? startKey.replaceAll(" ", "").replace("Mayús", "Shift") : undefined}
      >
        <Circle size={14} fill="currentColor" aria-hidden="true" />
        <span className="rec-long">Grabar nueva rutina</span>
        {startKey && <kbd className="btn-kbd rec-long">{startKey}</kbd>}
        <span className="rec-short">Grabar</span>
      </button>
      <QuitButton onQuit={onQuit} />
    </header>
  );
}

function QuitButton({ onQuit }: { onQuit: () => void }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);
  return (
    <div className="menu-wrap" ref={ref}>
      <button
        className="icon-btn quit-btn"
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        aria-label="Cerrar Rutinas"
        title="Cerrar Rutinas"
      >
        <Power size={18} />
      </button>
      {open && (
        <div className="quit-menu" role="dialog" aria-label="Cerrar Rutinas">
          <p>
            <strong>¿Cerrar Rutinas?</strong>
            Tus rutinas quedan guardadas. Para volver, ábrela desde el menú Inicio o el acceso directo.
          </p>
          <div className="quit-actions">
            <button className="btn btn-ghost btn-sm" onClick={() => setOpen(false)}>
              Cancelar
            </button>
            <button className="btn btn-rust btn-sm" onClick={onQuit} autoFocus>
              Cerrar Rutinas
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
