export const clock = (iso: string) => new Date(iso).toLocaleTimeString([], { hour12: false });

export const duration = (seconds: number) =>
  seconds < 60 ? `${Math.round(seconds)}s` : `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;

export const NAMES: Record<string, string> = {
  api: "Orders API",
  worker: "Fulfilment worker",
  postgres: "PostgreSQL",
  redis: "Redis",
};

export const ROLES: Record<string, string> = {
  api: "FastAPI service",
  worker: "Queue consumer",
  postgres: "Primary database",
  redis: "Queue and logs",
};

export const SERIES: Record<string, string> = {
  api: "#4cc9b0",
  worker: "#f2b155",
  postgres: "#6ea8fe",
  redis: "#f07c6c",
};
