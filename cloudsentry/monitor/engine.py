"""Alerting logic, kept free of I/O so it can be tested directly."""

from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class Probe:
    ok: bool
    latency_ms: float
    detail: str = ""


@dataclass(frozen=True)
class Rule:
    fail_after: int = 3
    recover_after: int = 2
    slow_ms: float = 500.0


@dataclass
class Incident:
    id: int
    service: str
    severity: str
    summary: str
    opened_at: str
    resolved_at: str | None = None
    duration_s: float | None = None


@dataclass
class ServiceState:
    name: str
    status: str = "unknown"
    detail: str = ""
    bad_streak: int = 0
    good_streak: int = 0
    total: int = 0
    passed: int = 0
    history: deque = field(default_factory=lambda: deque(maxlen=60))

    def snapshot(self) -> dict[str, object]:
        return {
            "name": self.name,
            "status": self.status,
            "detail": self.detail,
            "uptime": round(100 * self.passed / self.total, 2) if self.total else None,
            "latency_ms": self.history[-1]["latency_ms"] if self.history else None,
            "history": list(self.history),
        }


LABELS = {"api": "Orders API", "worker": "Worker", "postgres": "PostgreSQL", "redis": "Redis"}


class AlertEngine:
    def __init__(self, services: list[str], rule: Rule = Rule()) -> None:
        self.rule = rule
        self.services = {name: ServiceState(name) for name in services}
        self.incidents: list[Incident] = []
        self._opened: dict[str, datetime] = {}
        self._next_id = 1

    def open_incident(self, service: str) -> Incident | None:
        return next(
            (i for i in self.incidents if i.service == service and i.resolved_at is None), None
        )

    def observe(self, name: str, probe: Probe, now: datetime | None = None) -> Incident | None:
        """Record a probe. Returns an incident only when one opens, escalates or resolves."""
        now = now or datetime.now(timezone.utc)
        state = self.services[name]
        slow = probe.ok and probe.latency_ms > self.rule.slow_ms
        state.total += 1
        state.passed += probe.ok
        state.detail = probe.detail
        state.history.append(
            {"ts": now.isoformat(), "latency_ms": round(probe.latency_ms, 1), "ok": probe.ok}
        )
        incident = self.open_incident(name)

        if probe.ok and not slow:
            state.good_streak += 1
            state.bad_streak = 0
            if incident and state.good_streak >= self.rule.recover_after:
                incident.resolved_at = now.isoformat()
                incident.duration_s = round((now - self._opened[name]).total_seconds(), 1)
                state.status = "healthy"
                return incident
            if not incident:
                state.status = "healthy"
            return None

        state.bad_streak += 1
        state.good_streak = 0
        severity = "warning" if slow else "critical"
        if state.bad_streak < self.rule.fail_after:
            return None
        state.status = "degraded" if slow else "down"
        label = LABELS.get(name, name)
        summary = (
            f"{label} latency above {self.rule.slow_ms:.0f} ms"
            if slow
            else f"{label} failing health checks: {probe.detail or 'no response'}"
        )
        if incident is None:
            incident = Incident(self._next_id, name, severity, summary, now.isoformat())
            self._next_id += 1
            self._opened[name] = now
            self.incidents.append(incident)
            del self.incidents[:-100]
            return incident
        if incident.severity == "warning" and severity == "critical":
            incident.severity, incident.summary = severity, summary
            return incident
        return None

    def incident_list(self) -> list[dict[str, object]]:
        return [asdict(i) for i in reversed(self.incidents)]
