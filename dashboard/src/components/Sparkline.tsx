import type { Sample } from "../api";

const WIDTH = 240;
const HEIGHT = 44;
const SLOTS = 60;

export default function Sparkline({ samples }: { samples: Sample[] }) {
  const peak = Math.max(50, ...samples.map((s) => s.latency_ms));
  const step = WIDTH / SLOTS;
  const offset = SLOTS - samples.length;
  return (
    <svg className="spark" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} preserveAspectRatio="none" role="img" aria-label="Recent probe latency">
      {samples.map((sample, i) => {
        const height = sample.ok ? Math.max(3, (sample.latency_ms / peak) * HEIGHT) : HEIGHT;
        const tone = !sample.ok ? "bad" : sample.latency_ms > 500 ? "slow" : "good";
        return (
          <rect key={sample.ts} className={tone} x={(offset + i) * step} y={HEIGHT - height} width={step - 1} height={height}>
            <title>{sample.ok ? `${sample.latency_ms} ms` : "failed"}</title>
          </rect>
        );
      })}
    </svg>
  );
}
