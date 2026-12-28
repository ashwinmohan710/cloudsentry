import type { Service } from "../api";
import { NAMES } from "../format";
import Sparkline from "./Sparkline";

export default function ServiceCard({ service }: { service: Service }) {
  return (
    <article className={`card service ${service.status}`}>
      <header>
        <h3>{NAMES[service.name] ?? service.name}</h3>
        <span className={`badge ${service.status}`}>{service.status}</span>
      </header>
      <dl>
        <div>
          <dt>Latency</dt>
          <dd>{service.latency_ms === null ? "-" : `${service.latency_ms.toFixed(1)} ms`}</dd>
        </div>
        <div>
          <dt>Availability</dt>
          <dd>{service.uptime === null ? "-" : `${service.uptime.toFixed(1)}%`}</dd>
        </div>
      </dl>
      <Sparkline samples={service.history} />
      <p className="detail">{service.status === "healthy" ? "All checks passing" : service.detail || "Waiting for checks"}</p>
    </article>
  );
}
