import { CircleAlert, CircleCheck, Info, X } from "lucide-react";
import type { Toast } from "../hooks";

const ICON = { ok: CircleCheck, error: CircleAlert, info: Info };

export function Toasts({ toasts, onDismiss }: { toasts: Toast[]; onDismiss: (id: number) => void }) {
  return (
    <div className="toasts" aria-live="polite">
      {toasts.map((t) => {
        const Icon = ICON[t.tone];
        return (
          <div className="toast" key={t.id} data-tone={t.tone} role={t.tone === "error" ? "alert" : "status"}>
            <Icon size={18} aria-hidden="true" />
            <p>{t.text}</p>
            <button className="icon-btn" onClick={() => onDismiss(t.id)} aria-label="Cerrar aviso">
              <X size={16} />
            </button>
          </div>
        );
      })}
    </div>
  );
}
