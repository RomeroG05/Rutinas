import { TriangleAlert, Unplug } from "lucide-react";
import type { SystemInfo } from "../types";

export function Notices({ system, offline }: { system: SystemInfo | null; offline: boolean }) {
  return (
    <>
      {offline && (
        <div className="notice" role="alert">
          <Unplug size={20} aria-hidden="true" />
          <div>
            <strong>Se perdió la conexión con Rutinas</strong>
            <p>La ventana del programa se cerró o se detuvo. Vuelve a abrir Rutinas con el acceso directo o con el archivo «iniciar».</p>
          </div>
        </div>
      )}
      {system?.warnings.map((w) => (
        <div className="notice" role="alert" key={w.code}>
          <TriangleAlert size={20} aria-hidden="true" />
          <div>
            <strong>{w.title}</strong>
            <p>{w.text}</p>
          </div>
        </div>
      ))}
    </>
  );
}
