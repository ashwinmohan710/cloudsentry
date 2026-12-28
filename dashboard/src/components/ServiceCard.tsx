import type { Service } from "../api";
import { NAMES, ROLES } from "../format";
import Icon from "./Icon";
import Sparkline from "./Sparkline";

export default function ServiceCard({ service }: { service: Service }) {
  return (
    <article className={`card service ${service.status}`}>
      <header>
        <span className="tile">
          <Icon name={service.name} />
        </span>
        <div>
          <h3>{NAMES[service.name] ?? service.name}</h3>
          <p>{ROLES[service.name]}</p>
        </div>
        <span className={`badge ${service.status}`}>{service.status}</span>
      </header>
      <dl>
        <div>
          <dt>Latency</dt>
          <dd>
            {service.latency_ms === null ? "-" : service.latency_ms.toFixed(1)}
            <small> ms</small>
          </dd>
        </div>
        <div>
          <dt>Availability</dt>
          <dd>
            {service.uptime === null ? "-" : service.uptime.toFixed(1)}
            <small> %</small>
          </dd>
        </div>
      </dl>
      <Sparkline samples={service.history} />
      <p className="detail">{service.status === "healthy" ? "All checks passing" : service.detail || "Waiting for checks"}</p>
    </article>
  );
}
