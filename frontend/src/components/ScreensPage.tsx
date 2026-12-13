import { RefreshCw } from "lucide-react";
import type { SystemInfo } from "../types";
import { MonitorMap } from "./MonitorMap";

export function ScreensPage({ system, onRefresh }: { system: SystemInfo | null; onRefresh: () => void }) {
  const monitors = system?.monitors ?? [];
  return (
    <>
      <div className="page-head">
        <h1>Pantallas</h1>
        <p>Así ve Rutinas tus monitores ahora mismo. Si conectas o desconectas uno, pulsa «Volver a detectar».</p>
      </div>
      <div className="two-col">
        <section className="panel">
          <div className="panel-head">
            <h2>Monitores conectados</h2>
            <div className="right">
              <button className="btn btn-sm" onClick={onRefresh}>
                <RefreshCw size={15} aria-hidden="true" />
                Volver a detectar
              </button>
            </div>
          </div>
          <div className="panel-body">
            {system ? <MonitorMap monitors={monitors} height={280} legend={false} /> : <div className="skeleton" style={{ height: 280 }} />}
            <dl className="facts num">
              {monitors.map((m) => (
                <div key={m.index} style={{ display: "contents" }}>
                  <dt>Monitor {m.index + 1}</dt>
                  <dd>
                    {m.width}×{m.height} px{m.primary ? " · principal" : ""}
                    {m.scale ? ` · escala ${Math.round(m.scale * 100)} %` : ""} · posición {m.x}, {m.y}
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        </section>
        <section className="panel">
          <div className="panel-head">
            <h2>Rutinas que funcionan en cualquier pantalla</h2>
          </div>
          <div className="panel-body prose">
            <p>
              Cada clic se guarda junto con el monitor donde ocurrió y su posición dentro de él, no solo como un punto del
              escritorio.
            </p>
            <h3>Si reproduces con las mismas pantallas</h3>
            <p>Los clics caen en el píxel exacto donde los hiciste.</p>
            <h3>Si cambian la resolución o el número de monitores</h3>
            <p>
              Lo grabado en el principal va al principal, y los demás monitores se emparejan de izquierda a derecha. Si un
              monitor ya no existe, sus pasos pasan al principal.
            </p>
            <p>
              Cerca de los bordes se respeta la distancia al borde (la barra de direcciones, el botón de cerrar o la barra
              de tareas siguen en su sitio); en el centro se usa la proporción. Puedes cambiar este ajuste en cada rutina.
            </p>
            <h3>Truco para rutinas a prueba de todo</h3>
            <p>
              Usa los pasos «Abrir página web» y «Abrir programa» en vez de buscar iconos con el ratón, y maximiza las
              ventanas antes de hacer clic dentro de ellas.
            </p>
          </div>
        </section>
      </div>
    </>
  );
}
