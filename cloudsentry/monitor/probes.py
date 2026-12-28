import time

import httpx
import psycopg
import redis

from cloudsentry.api.main import QUEUE
from cloudsentry.monitor.engine import Probe
from cloudsentry.worker.main import HEARTBEAT

QUEUE_LIMIT = 25


def _timed(started: float, ok: bool, detail: str = "") -> Probe:
    return Probe(ok, (time.perf_counter() - started) * 1000, detail)


async def probe_api(client: httpx.AsyncClient) -> Probe:
    started = time.perf_counter()
    try:
        response = await client.get("/health", timeout=2)
    except httpx.HTTPError as exc:
        return _timed(started, False, type(exc).__name__)
    if response.status_code == 200:
        return _timed(started, True)
    checks = response.json().get("checks", {})
    failed = ", ".join(f"{k} unavailable" for k, v in checks.items() if v != "ok")
    return _timed(started, False, failed or f"HTTP {response.status_code}")


def probe_postgres(url: str) -> Probe:
    started = time.perf_counter()
    try:
        with psycopg.connect(url, connect_timeout=2) as conn:
            conn.execute("SELECT 1")
    except psycopg.Error as exc:
        return _timed(started, False, type(exc).__name__)
    return _timed(started, True)


def probe_redis(client: redis.Redis) -> Probe:
    started = time.perf_counter()
    try:
        client.ping()
    except redis.RedisError as exc:
        return _timed(started, False, type(exc).__name__)
    return _timed(started, True)


def probe_worker(client: redis.Redis) -> tuple[Probe, int]:
    """The worker is healthy when it has a fresh heartbeat and the queue is not backing up."""
    started = time.perf_counter()
    try:
        alive = bool(client.exists(HEARTBEAT))
        depth = int(client.llen(QUEUE))
    except redis.RedisError as exc:
        return _timed(started, False, type(exc).__name__), 0
    if not alive:
        return _timed(started, False, "heartbeat missing"), depth
    if depth > QUEUE_LIMIT:
        return _timed(started, False, f"queue backlog of {depth}"), depth
    return _timed(started, True), depth
