export type Status = "healthy" | "degraded" | "down" | "unknown";

export interface Sample {
  ts: string;
  latency_ms: number;
  ok: boolean;
}

export interface Service {
  name: string;
  status: Status;
  detail: string;
  uptime: number | null;
  latency_ms: number | null;
  history: Sample[];
}

export interface Incident {
  id: number;
  service: string;
  severity: "warning" | "critical";
  summary: string;
  opened_at: string;
  resolved_at: string | null;
  duration_s: number | null;
}

export interface ActiveFault {
  service: string;
  kind: string;
  seconds_left: number;
}

export interface Overview {
  services: Service[];
  incidents: Incident[];
  faults: ActiveFault[];
  queue_depth: number;
  chaos_enabled: boolean;
}

export interface LogEntry {
  ts: string;
  service: string;
  level: string;
  message: string;
}

export async function request<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(30_000),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(typeof error.detail === "string" ? error.detail : `HTTP ${response.status}`);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}
