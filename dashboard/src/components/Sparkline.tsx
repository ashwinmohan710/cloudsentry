import type { Sample } from "../api";

const SLOTS = 40;
const WIDTH = 240;

/** One block per health check, newest on the right. */
export default function Sparkline({ samples }: { samples: Sample[] }) {
  const recent = samples.slice(-SLOTS);
  const step = WIDTH / SLOTS;
  return (
    <svg className="strip" viewBox={`0 0 ${WIDTH} 22`} preserveAspectRatio="none" role="img" aria-label="Recent health checks">
      {Array.from({ length: SLOTS }, (_, i) => {
        const sample = recent[i - (SLOTS - recent.length)];
        const tone = !sample ? "none" : !sample.ok ? "bad" : sample.latency_ms > 500 ? "slow" : "good";
        return <rect key={i} className={tone} x={i * step} y="0" width={step - 2} height="22" rx="1.5" />;
      })}
    </svg>
  );
}
