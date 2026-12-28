import type { Incident } from "../api";
import { clock, duration } from "../format";

export default function Incidents({ incidents }: { incidents: Incident[] }) {
  return (
    <section className="card" id="incidents">
      <h2>Incidents</h2>
      {incidents.length === 0 ? (
        <p className="empty">No incidents recorded. Run a failure test to see detection and recovery.</p>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Opened</th>
                <th>Severity</th>
                <th>Summary</th>
                <th>State</th>
              </tr>
            </thead>
            <tbody>
              {incidents.map((incident) => (
                <tr key={incident.id}>
                  <td className="mono">{clock(incident.opened_at)}</td>
                  <td>
                    <span className={`badge ${incident.severity === "critical" ? "down" : "degraded"}`}>{incident.severity}</span>
                  </td>
                  <td>{incident.summary}</td>
                  <td>{incident.duration_s === null ? <strong>Open</strong> : `Recovered in ${duration(incident.duration_s)}`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
