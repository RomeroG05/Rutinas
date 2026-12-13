import { useEffect, useId, useState } from "react";
import { api } from "../api";
import { HotkeyField } from "./HotkeyField";
import type { AppSettings, SystemInfo } from "../types";

export function SettingsPage({
  system,
  onSaved,
  toast,
}: {
  system: SystemInfo | null;
  onSaved: () => void;
  toast: (text: string, tone?: "ok" | "error" | "info") => void;
}) {
  const id = useId();
  const [form, setForm] = useState<AppSettings | null>(system?.settings ?? null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (system && !form) setForm(system.settings);
  }, [system, form]);

  if (!form || !system) return <div className="skeleton" style={{ height: 320 }} />;

  const save = async (patch: Partial<AppSettings>) => {
    const next = { ...form, ...patch };
    setForm(next);
    setSaving(true);
    try {
      setForm(await api.saveSettings(next));
      onSaved();
      toast("Ajustes guardados.", "ok");
    } catch (e) {
      setForm(form);
      toast((e as Error).message, "error");
    } finally {
      setSaving(false);
    }
  };

  const session =
    system.os === "linux" ? (system.display_server === "x11" ? "Xorg (compatible)" : system.display_server === "wayland" ? "Wayland (no compatible)" : "sin pantalla") : "Escritorio de Windows";

  return (
    <>
      <div className="page-head">
        <h1>Ajustes</h1>
        <p>Las teclas funcionan desde cualquier programa, aunque esta ventana esté minimizada.</p>
      </div>
      <div className="two-col">
        <section className="panel">
          <div className="panel-head">
            <h2>Teclas de control</h2>
          </div>
          <div className="panel-body">
            <p className="hint">
              Pulsa «Cambiar» y después la tecla o la combinación que quieras, por ejemplo <kbd>F8</kbd> o{" "}
              <kbd>Ctrl + Mayús + R</kbd>. Funcionan desde cualquier programa.
            </p>
            <HotkeyField
              label="Empezar a grabar"
              value={form.start_record_key}
              optional
              disabled={saving}
              onSave={(v) => save({ start_record_key: v })}
              hint="Empieza una grabación nueva sin abrir Rutinas, tras la cuenta atrás. Usa la pantalla elegida la última vez."
            />
            <HotkeyField
              label="Terminar la grabación"
              value={form.stop_record_key}
              disabled={saving}
              onSave={(v) => save({ stop_record_key: v })}
              hint="No se graba: puedes pulsarla sin que aparezca en la rutina. Puede ser la misma que la de empezar."
            />
            <HotkeyField
              label="Detener la reproducción"
              value={form.abort_play_key}
              disabled={saving}
              onSave={(v) => save({ abort_play_key: v })}
              hint="Para la rutina al instante, también en repeticiones sin fin."
            />
            <div className="field">
              <label htmlFor={`${id}cd`}>Cuenta atrás antes de empezar</label>
              <span className="inline-field">
                <input
                  id={`${id}cd`}
                  className="input input-num num"
                  type="number"
                  min={0}
                  max={30}
                  value={form.countdown}
                  onChange={(e) => setForm({ ...form, countdown: Number(e.target.value) })}
                  onBlur={(e) => save({ countdown: Math.min(Math.max(Number(e.target.value) || 0, 0), 30) })}
                />
                <span className="hint">segundos, al grabar y al reproducir</span>
              </span>
            </div>
            <label className="switch">
              <input type="checkbox" checked={form.sounds} onChange={(e) => save({ sounds: e.target.checked })} />
              <span className="track" aria-hidden="true" />
              <span>
                <strong style={{ display: "block", fontSize: "var(--fs-md)" }}>Sonido al empezar y al terminar de grabar</strong>
                <span className="hint">Un aviso corto te confirma que la grabación ha empezado y que ha terminado, aunque no veas esta ventana.</span>
              </span>
            </label>
          </div>
        </section>
        <section className="panel">
          <div className="panel-head">
            <h2>Este equipo</h2>
          </div>
          <div className="panel-body">
            <dl className="facts num">
              <dt>Sistema</dt>
              <dd>{system.os_label}</dd>
              <dt>Sesión gráfica</dt>
              <dd>{session}</dd>
              <dt>Control de ratón y teclado</dt>
              <dd>{system.engine_ready ? "Activo" : "No disponible"}</dd>
              <dt>Monitores</dt>
              <dd>{system.monitors.length}</dd>
              <dt>Versión de Rutinas</dt>
              <dd>
                {system.version}
                {system.installed ? " · instalada" : " · desde el código"}
              </dd>
            </dl>
          </div>
        </section>
      </div>
    </>
  );
}
