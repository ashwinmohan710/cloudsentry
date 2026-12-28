import type { Overview } from "./api";
import Controls from "./components/Controls";
import Incidents from "./components/Incidents";
import Logs from "./components/Logs";
import ServiceCard from "./components/ServiceCard";
import { usePoll } from "./usePoll";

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

  return (
    <>
      <nav>
        <span className="brand">CloudSentry</span>
        <span className="sub">Infrastructure reliability</span>
        <span className={`live ${state}`}>{error ? "Offline" : "Live"}</span>
      </nav>
      <main>
        <section className={`summary card ${state}`}>
          <h1>{headline}</h1>
          <dl>
            <div>
              <dt>Queue depth</dt>
              <dd>{data?.queue_depth ?? "-"}</dd>
            </div>
            <div>
              <dt>Incidents</dt>
              <dd>{data?.incidents.length ?? "-"}</dd>
            </div>
            <div>
              <dt>Mean time to recovery</dt>
              <dd>{mttr === null ? "-" : `${mttr.toFixed(1)}s`}</dd>
            </div>
          </dl>
        </section>
        <div className="services">
          {data?.services.map((s) => <ServiceCard key={s.name} service={s} />)}
        </div>
        <div className="columns">
          <div className="stack">
            <Incidents incidents={data?.incidents ?? []} />
            <Logs />
          </div>
          <Controls faults={data?.faults ?? []} enabled={data?.chaos_enabled ?? false} />
        </div>
      </main>
    </>
  );
}
