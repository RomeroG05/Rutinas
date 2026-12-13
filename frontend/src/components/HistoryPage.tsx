import { useEffect, useState } from "react";
import { api } from "../api";
import { dateTime, repeatLabel, seconds } from "../format";
import type { Run } from "../types";

const STATUS = { running: "En curso", completed: "Completada", stopped: "Detenida", error: "Falló" };

export function HistoryPage({ version }: { version: number }) {
  const [runs, setRuns] = useState<Run[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .runs()
      .then(setRuns)
      .catch((e) => setError(e.message));
  }, [version]);

  return (
    <>
      <div className="page-head">
        <h1>Historial</h1>
        <p>Las últimas 100 reproducciones: cuándo empezaron, cuánto duraron y cómo terminaron.</p>
      </div>
      <section className="panel">
        {error ? (
          <p className="empty-line">{error}</p>
        ) : runs === null ? (
          <div className="skeleton" style={{ height: 240 }} />
        ) : runs.length === 0 ? (
          <p className="empty-line">Todavía no has reproducido ninguna rutina. Cuando lo hagas, aparecerá aquí.</p>
        ) : (
          <div style={{ overflowX: "auto" }}>
            <table className="runs">
              <thead>
                <tr>
                  <th scope="col">Rutina</th>
                  <th scope="col">Inicio</th>
                  <th scope="col">Duración</th>
                  <th scope="col">Vueltas</th>
                  <th scope="col">Estado</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => {
                  const dur = r.finished_at ? (new Date(r.finished_at).getTime() - new Date(r.started_at).getTime()) / 1000 : null;
                  return (
                    <tr key={r.id}>
                      <td>
                        <a href={`#/r/${r.routine_id}`}>{r.routine_name}</a>
                      </td>
                      <td>{dateTime(r.started_at)}</td>
                      <td>{dur === null ? "—" : seconds(dur)}</td>
                      <td>
                        {r.iterations} de {repeatLabel(r.options?.repeat ?? 1)}
                      </td>
                      <td>
                        <span className="chip" data-s={r.status} title={r.error || undefined}>
                          {STATUS[r.status]}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
