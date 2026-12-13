import { useEffect, useRef, useState, type ReactNode } from "react";
import { STEP_META, type InsertableType } from "../steps";

const OPTIONS: { type: InsertableType; text: string }[] = [
  { type: "wait", text: "Da tiempo a que cargue una página o programa" },
  { type: "open_url", text: "Abre una dirección en tu navegador" },
  { type: "launch", text: "Abre una aplicación por su nombre" },
  { type: "text", text: "Escribe un texto donde esté el cursor" },
  { type: "key", text: "Enter, Tab, Esc, flechas, multimedia…" },
  { type: "hotkey", text: "Combinaciones como Ctrl + T o Alt + F4" },
];

export function AddStepMenu({ onPick, children }: { onPick: (t: InsertableType) => void; children: ReactNode }) {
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
      <button className="btn" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        {children}
      </button>
      {open && (
        <div className="menu" data-side="up" role="menu">
          {OPTIONS.map(({ type, text }, i) => {
            const meta = STEP_META[type];
            const Icon = meta.icon;
            return (
              <button
                key={type}
                role="menuitem"
                autoFocus={i === 0}
                onClick={() => {
                  setOpen(false);
                  onPick(type);
                }}
              >
                <span className="step-icon" data-lane={meta.lane} aria-hidden="true">
                  <Icon size={16} />
                </span>
                <div>
                  <strong>{meta.name}</strong>
                  <span>{text}</span>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
