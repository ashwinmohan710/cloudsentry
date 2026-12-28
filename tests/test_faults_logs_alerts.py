import json
import logging

import fakeredis
import pytest

from cloudsentry.common import faults
from cloudsentry.common.logs import LOG_STREAM, JsonFormatter, RedisStreamHandler
from cloudsentry.monitor.alerts import Notifier
from cloudsentry.monitor.engine import Incident
from cloudsentry.monitor.probes import probe_worker


@pytest.fixture
def client():
    return fakeredis.FakeRedis(decode_responses=True)


def test_faults_expire_and_are_capped(client):
    faults.inject(client, "api", "latency", 9999)
    assert faults.active(client)[0]["seconds_left"] <= faults.MAX_SECONDS
    faults.clear(client)
    assert faults.active(client) == []


def test_crash_fault_fires_once(client):
    faults.inject(client, "worker", "crash", 30)
    assert faults.consume(client, "worker", "crash")
    assert not faults.consume(client, "worker", "crash")


def test_unknown_fault_is_rejected(client):
    with pytest.raises(ValueError):
        faults.inject(client, "api", "meltdown", 10)


def test_logs_reach_the_central_stream(client):
    logger = logging.getLogger("test.central")
    logger.addHandler(RedisStreamHandler(client, JsonFormatter("api")))
    logger.warning("disk %s", "full")
    fields = client.xrevrange(LOG_STREAM)[0][1]
    assert (fields["service"], fields["message"]) == ("api", "disk full")


def test_worker_without_heartbeat_is_unhealthy(client):
    probe, depth = probe_worker(client)
    assert not probe.ok and depth == 0


def test_notifier_publishes_to_sns_and_survives_failure():
    sent = []

    class Sns:
        def publish(self, **kwargs):
            sent.append(kwargs)
            raise RuntimeError("throttled")

    incident = Incident(1, "api", "critical", "api down", "2026-01-01T00:00:00+00:00")
    Notifier("arn:aws:sns:test", logging.getLogger("test.alerts"), Sns()).send(incident)
    assert json.loads(sent[0]["Message"])["service"] == "api"
