import { useEffect, useId, useState } from "react";
import { api } from "../api";
import { AiSettings } from "./AiSettings";
import { HotkeyField } from "./HotkeyField";
import { UpdatePanel } from "./UpdatePanel";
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
              <dt>Teclado y ratón al reproducir</dt>
              <dd>{INPUT_LABEL[system.input?.method] ?? "—"}</dd>
              <dt>Versión de Rutinas</dt>
              <dd>
                {system.version}
                {system.installed ? " · instalada" : " · desde el código"}
              </dd>
            </dl>
            <UpdatePanel version={system.version} toast={toast} />
            {system.input?.method === "xtest" && (
              <div className="linux-uinput">
                <p className="hint">
                  Para que los juegos reciban las teclas y la cámara como de un teclado y un ratón reales, activa
                  <strong> uinput</strong>. El paquete .deb lo hace al instalarse; si usas la versión portable o el
                  código, ejecuta una vez en una terminal y reinicia la sesión:
                </p>
                <pre className="cmd">
                  {"echo 'KERNEL==\"uinput\", SUBSYSTEM==\"misc\", TAG+=\"uaccess\", OPTIONS+=\"static_node=uinput\"' | sudo tee /etc/udev/rules.d/60-rutinas-uinput.rules\necho uinput | sudo tee /etc/modules-load.d/rutinas-uinput.conf\nsudo modprobe uinput\nsudo udevadm control --reload-rules && sudo udevadm trigger"}
                </pre>
              </div>
            )}
          </div>
        </section>
      </div>
      <div className="two-col">
        <AiSettings form={form} save={save} saving={saving} toast={toast} />
        <VideoSettings form={form} save={save} saving={saving} toast={toast} />
      </div>
    </>
  );
}

const INPUT_LABEL: Record<string, string> = {
  sendinput: "SendInput y Raw Input de Windows",
  uinput: "uinput (teclado y ratón virtuales del núcleo)",
  xtest: "XTest del servidor X",
  none: "No disponible",
};

const QUALITY: { value: AppSettings["video_quality"]; label: string; hint: string }[] = [
  { value: "off", label: "Sin vídeo", hint: "Solo se guardan los pasos. La vista previa no estará disponible." },
  { value: "low", label: "Baja · 5 imágenes por segundo", hint: "Unos 8 MB por minuto de grabación." },
  { value: "medium", label: "Media · 8 imágenes por segundo", hint: "Unos 25 MB por minuto de grabación. Recomendada." },
  { value: "high", label: "Alta · 12 imágenes por segundo", hint: "Unos 80 MB por minuto de grabación. Más nítida." },
];

function VideoSettings({
  form,
  save,
  saving,
  toast,
}: {
  form: AppSettings;
  save: (patch: Partial<AppSettings>) => void;
  saving: boolean;
  toast: (text: string, tone?: "ok" | "error" | "info") => void;
}) {
  const id = useId();
  const [usage, setUsage] = useState<{ bytes: number; videos: number } | null>(null);
  const [confirm, setConfirm] = useState(false);

  useEffect(() => {
    api.mediaUsage().then(setUsage).catch(() => undefined);
  }, []);

  const clear = async () => {
    try {
      setUsage(await api.deleteAllMedia());
      setConfirm(false);
      toast("Vídeos borrados. Las rutinas siguen igual.", "info");
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const size = usage ? `${new Intl.NumberFormat("es", { maximumFractionDigits: 1 }).format(usage.bytes / 1e6)} MB` : "…";
  const current = QUALITY.find((q) => q.value === form.video_quality) ?? QUALITY[2];

  return (
    <section className="panel" aria-labelledby={`${id}t`}>
      <div className="panel-head">
        <h2 id={`${id}t`}>Vídeo de las grabaciones</h2>
      </div>
      <div className="panel-body">
        <p className="hint">
          Mientras grabas, Rutinas guarda un vídeo ligero de la pantalla. En el editor puedes verlo junto a los pasos,
          imagen a imagen, para saber qué pasaba en cada momento.
        </p>
        <div className="field">
          <label htmlFor={`${id}q`}>Calidad</label>
          <select
            id={`${id}q`}
            className="select"
            value={form.video_quality}
            disabled={saving}
            onChange={(e) => save({ video_quality: e.target.value as AppSettings["video_quality"] })}
          >
            {QUALITY.map((q) => (
              <option key={q.value} value={q.value}>
                {q.label}
              </option>
            ))}
          </select>
          <span className="hint">{current.hint}</span>
        </div>
        <div className="field">
          <span className="field-label">Espacio usado</span>
          <span className="key-saved num">
            <span>
              {size}
              {usage && <span className="hint"> · {usage.videos === 1 ? "1 vídeo" : `${usage.videos} vídeos`}</span>}
            </span>
            {usage && usage.videos > 0 &&
              (confirm ? (
                <span className="preview-confirm">
                  <button className="btn btn-sm btn-rust" onClick={clear}>
                    Borrar todos
                  </button>
                  <button className="btn btn-sm btn-ghost" onClick={() => setConfirm(false)}>
                    Cancelar
                  </button>
                </span>
              ) : (
                <button className="btn btn-sm btn-ghost" onClick={() => setConfirm(true)}>
                  Borrar todos los vídeos
                </button>
              ))}
          </span>
          <span className="hint">Borrar los vídeos no cambia las rutinas. Se conserva la captura del punto de inicio.</span>
        </div>
      </div>
    </section>
  );
}
