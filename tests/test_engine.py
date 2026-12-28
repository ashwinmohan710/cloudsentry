from datetime import datetime, timedelta, timezone

from cloudsentry.monitor.engine import AlertEngine, Probe

START = datetime(2026, 1, 1, tzinfo=timezone.utc)
OK, FAIL, SLOW = Probe(True, 5), Probe(False, 5, "refused"), Probe(True, 900)


def feed(engine, probes):
    return [
        engine.observe("api", p, START + timedelta(seconds=2 * i)) for i, p in enumerate(probes)
    ]


def test_incident_needs_consecutive_failures():
    engine = AlertEngine(["api"])
    assert not any(feed(engine, [FAIL, FAIL, OK, FAIL, FAIL]))
    assert engine.incidents == []


def test_incident_opens_once_and_resolves():
    engine = AlertEngine(["api"])
    events = feed(engine, [FAIL] * 5 + [OK, OK])
    assert [i for i, e in enumerate(events) if e] == [2, 6]
    assert engine.incidents[0].duration_s == 8
    assert engine.services["api"].status == "healthy"


def test_slow_service_warns_then_escalates():
    engine = AlertEngine(["api"])
    feed(engine, [SLOW] * 3)
    assert engine.incidents[0].severity == "warning"
    assert engine.services["api"].status == "degraded"
    feed(engine, [FAIL])
    assert engine.incidents[0].severity == "critical"
    assert len(engine.incidents) == 1


def test_uptime_counts_failed_probes():
    engine = AlertEngine(["api"])
    feed(engine, [OK, OK, OK, FAIL])
    assert engine.services["api"].snapshot()["uptime"] == 75.0
