import type { Service } from "../api";
import { NAMES, SERIES } from "../format";

const WIDTH = 600;
const HEIGHT = 190;
const SLOTS = 60;
const TICKS = [1000, 100, 10, 1];

// Log scale, so a 1 ms cache ping and a 1 s slow request are both readable.
const y = (ms: number) => HEIGHT - (Math.log10(Math.min(Math.max(ms, 0.3), 2000) / 0.3) / Math.log10(2000 / 0.3)) * HEIGHT;
const x = (i: number) => (i / (SLOTS - 1)) * WIDTH;

export default function LatencyChart({ services }: { services: Service[] }) {
  return (
    <section className="card chart" id="latency">
      <header className="row">
        <h2>Probe latency</h2>
        <ul className="legend">
          {services.map((s) => (
            <li key={s.name}>
              <span style={{ background: SERIES[s.name] }} />
              {NAMES[s.name]}
            </li>
          ))}
        </ul>
      </header>
      <div className="plot">
        <div className="axis">
          {TICKS.map((t) => (
            <span key={t} style={{ top: `${(y(t) / HEIGHT) * 100}%` }}>{t >= 1000 ? "1 s" : `${t} ms`}</span>
          ))}
        </div>
        <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none" role="img" aria-label="Latency of each service over the last two minutes">
          {TICKS.map((t) => (
            <line key={t} className="grid" x1="0" x2={WIDTH} y1={y(t)} y2={y(t)} />
          ))}
          <line className="threshold" x1="0" x2={WIDTH} y1={y(500)} y2={y(500)} />
          {services.map((s) => {
            const offset = SLOTS - s.history.length;
            const points = s.history.map((p, i) => `${x(offset + i)},${y(p.latency_ms)}`).join(" ");
            return (
              <g key={s.name}>
                <polyline points={points} fill="none" stroke={SERIES[s.name]} />
                {s.history.map((p, i) => (!p.ok ? <line key={p.ts} className="failure" stroke={SERIES[s.name]} x1={x(offset + i)} x2={x(offset + i)} y1={y(p.latency_ms) - 6} y2={y(p.latency_ms) + 6} /> : null))}
              </g>
            );
          })}
        </svg>
      </div>
      <p className="caption">Last two minutes, logarithmic scale. Vertical ticks mark failed checks; the dashed line is the slow threshold.</p>
    </section>
  );
}
