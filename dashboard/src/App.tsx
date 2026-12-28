import type { Overview } from "./api";
import Controls from "./components/Controls";
import Icon from "./components/Icon";
import LatencyChart from "./components/LatencyChart";
import Incidents from "./components/Incidents";
import Logs from "./components/Logs";
import ServiceCard from "./components/ServiceCard";
import { duration } from "./format";
import { usePoll } from "./usePoll";

const SECTIONS = [
  ["overview", "Overview"],
  ["latency", "Latency"],
  ["incidents", "Incidents"],
  ["logs", "Logs"],
  ["tests", "Failure tests"],
];

export default function App() {
  const { data, error } = usePoll<Overview>("/api/overview", 2000);
  const open = data?.incidents.filter((i) => !i.resolved_at) ?? [];
  const resolved = data?.incidents.filter((i) => i.duration_s !== null) ?? [];
  const mttr = resolved.length ? resolved.reduce((sum, i) => sum + (i.duration_s ?? 0), 0) / resolved.length : null;
  const state = error ? "down" : !data ? "unknown" : open.length ? (open.some((i) => i.severity === "critical") ? "down" : "degraded") : "healthy";
  const headline = error
    ? "Monitor unreachable"
    : !data
      ? "Connecting"
      : open.length
        ? `${open.length} open incident${open.length > 1 ? "s" : ""}`
        : "All systems operational";

  const services = data?.services ?? [];
  const measured = services.filter((s) => s.uptime !== null);
  const availability = measured.length ? measured.reduce((sum, s) => sum + (s.uptime ?? 0), 0) / measured.length : null;

  return (
    <div className="shell">
      <aside>
        <div className="brand">
          <span>
            <Icon name="shield" size={20} />
          </span>
          CloudSentry
        </div>
        <nav aria-label="Sections">
          {SECTIONS.map(([id, label]) => (
            <a key={id} href={`#${id}`}>
              <Icon name={id === "latency" ? "chart" : id === "incidents" ? "alert" : id === "tests" ? "test" : id} />
              {label}
            </a>
          ))}
        </nav>
        <p className={`live ${state}`}>{error ? "Monitor offline" : "Checking every 2s"}</p>
      </aside>
      <main>
        <header className="page" id="overview">
          <div>
            <h1>Overview</h1>
            <p>Health, incidents and recovery across the order platform</p>
          </div>
          <span className={`pill ${state}`}>{headline}</span>
        </header>
        <dl className="kpis">
          <div className="card">
            <dt>Availability</dt>
            <dd>{availability === null ? "-" : `${availability.toFixed(1)}%`}</dd>
            <small>Average across services</small>
          </div>
          <div className={`card ${open.length ? "alerting" : ""}`}>
            <dt>Open incidents</dt>
            <dd>{data ? open.length : "-"}</dd>
            <small>{data ? `${data.incidents.length} recorded` : "-"}</small>
          </div>
          <div className="card">
            <dt>Mean time to recovery</dt>
            <dd>{mttr === null ? "-" : duration(mttr)}</dd>
            <small>Resolved incidents</small>
          </div>
          <div className="card">
            <dt>Queue depth</dt>
            <dd>{data?.queue_depth ?? "-"}</dd>
            <small>Orders waiting</small>
          </div>
        </dl>
        <div className="services">
          {services.map((s) => (
            <ServiceCard key={s.name} service={s} />
          ))}
        </div>
        <div className="columns">
          <div className="stack">
            <LatencyChart services={services} />
            <Incidents incidents={data?.incidents ?? []} />
            <Logs />
          </div>
          <Controls faults={data?.faults ?? []} enabled={data?.chaos_enabled ?? false} />
        </div>
      </main>
    </div>
  );
}
