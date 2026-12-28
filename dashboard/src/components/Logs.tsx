import { useState } from "react";
import type { LogEntry } from "../api";
import { clock } from "../format";
import { usePoll } from "../usePoll";

export default function Logs() {
  const [service, setService] = useState("");
  const [level, setLevel] = useState("");
  const { data, error } = usePoll<LogEntry[]>(`/api/logs?limit=80&service=${service}&level=${level}`, 2000);

  return (
    <section className="card" id="logs">
      <header className="row">
        <h2>Logs</h2>
        <div className="filters">
          <select aria-label="Filter by service" value={service} onChange={(e) => setService(e.target.value)}>
            <option value="">All services</option>
            <option value="api">api</option>
            <option value="worker">worker</option>
            <option value="monitor">monitor</option>
          </select>
          <select aria-label="Filter by level" value={level} onChange={(e) => setLevel(e.target.value)}>
            <option value="">All levels</option>
            <option value="INFO">Info</option>
            <option value="WARNING">Warning</option>
            <option value="ERROR">Error</option>
          </select>
        </div>
      </header>
      <ol className="logs">
        {error && <li className="empty">{error}</li>}
        {!error && data?.length === 0 && <li className="empty">No matching log lines.</li>}
        {data?.map((entry, i) => (
          <li key={`${entry.ts}-${i}`} className={entry.level.toLowerCase()}>
            <time>{clock(entry.ts)}</time>
            <b>{entry.level}</b>
            <i>{entry.service}</i>
            <span>{entry.message}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
