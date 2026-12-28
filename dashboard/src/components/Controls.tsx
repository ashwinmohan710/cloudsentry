import { useState } from "react";
import { request, type ActiveFault } from "../api";
import { NAMES } from "../format";

const TESTS = [
  { service: "api", kind: "latency", label: "Slow responses", help: "Adds about 1s to every API request" },
  { service: "api", kind: "errors", label: "Server errors", help: "API answers every request with HTTP 500" },
  { service: "api", kind: "db_pool", label: "Exhaust DB pool", help: "Holds every database connection" },
  { service: "api", kind: "crash", label: "Crash API", help: "Kills the process; the supervisor restarts it" },
  { service: "worker", kind: "stall", label: "Stall worker", help: "Stops heartbeats and order processing" },
  { service: "worker", kind: "crash", label: "Crash worker", help: "Kills the process; the supervisor restarts it" },
];

export default function Controls({ faults, enabled }: { faults: ActiveFault[]; enabled: boolean }) {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const run = async (action: () => Promise<string>) => {
    setBusy(true);
    try {
      setMessage(await action());
    } catch (err) {
      setMessage((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const inject = (service: string, kind: string, label: string) =>
    run(async () => {
      await request("/api/faults", "POST", { service, kind, seconds: 30 });
      return `${label} started`;
    });

  return (
    <section className="card controls" id="tests">
      <h2>Failure tests</h2>
      <p className="hint">{enabled ? "Each test ends on its own after 30 seconds." : "Disabled in this environment."}</p>
      <div className="tests">
        {TESTS.map((test) => {
          const active = faults.find((f) => f.service === test.service && f.kind === test.kind);
          return (
            <button key={test.service + test.kind} className={active ? "active" : ""} disabled={!enabled || busy} title={test.help} onClick={() => inject(test.service, test.kind, test.label)}>
              <span>{test.label}</span>
              <small>{active ? `${active.seconds_left}s left` : NAMES[test.service]}</small>
            </button>
          );
        })}
      </div>
      <div className="actions">
        <button
          className="primary"
          disabled={!enabled || busy}
          onClick={() =>
            run(async () => {
              const result = await request<{ accepted: number; failed: number }>("/api/traffic", "POST", { count: 20 });
              return `${result.accepted} orders accepted, ${result.failed} failed`;
            })
          }
        >
          Send 20 orders
        </button>
        <button
          disabled={!enabled || busy}
          onClick={() =>
            run(async () => {
              await request("/api/faults", "DELETE");
              return "All tests stopped";
            })
          }
        >
          Stop all tests
        </button>
        <span role="status">{message}</span>
      </div>
    </section>
  );
}
