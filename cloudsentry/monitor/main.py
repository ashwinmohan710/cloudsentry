"""Monitor service: probes dependencies, raises incidents and serves the dashboard."""

import asyncio
import random
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx
import redis
from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, Gauge, generate_latest
from pydantic import BaseModel, Field

from cloudsentry.common import faults
from cloudsentry.common.config import Settings
from cloudsentry.common.logs import LOG_STREAM, setup_logging
from cloudsentry.monitor import probes
from cloudsentry.monitor.alerts import Notifier
from cloudsentry.monitor.engine import AlertEngine

UP = Gauge("service_up", "1 when the last probe passed", ["service"])
LATENCY = Gauge("service_probe_latency_ms", "Last probe latency", ["service"])
DEPTH = Gauge("order_queue_depth", "Orders waiting for the worker")
ITEMS = ("Sensor module", "Relay board", "Power supply", "Network switch", "Cable kit")

settings = Settings()
log = setup_logging("monitor", settings.redis_url)


async def monitor_loop(app: FastAPI) -> None:
    state = app.state
    while True:
        try:
            api, database, cache, (worker, depth) = await asyncio.gather(
                probes.probe_api(state.http),
                asyncio.to_thread(probes.probe_postgres, settings.database_url),
                asyncio.to_thread(probes.probe_redis, state.redis),
                asyncio.to_thread(probes.probe_worker, state.redis),
            )
            state.queue_depth = depth
            DEPTH.set(depth)
            results = {"api": api, "worker": worker, "postgres": database, "redis": cache}
            for name, probe in results.items():
                UP.labels(name).set(probe.ok)
                LATENCY.labels(name).set(probe.latency_ms)
                incident = state.engine.observe(name, probe)
                if incident:
                    await asyncio.to_thread(state.notifier.send, incident)
        except Exception:
            log.exception("Probe cycle failed")
        await asyncio.sleep(settings.probe_interval)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.redis = redis.Redis.from_url(
        settings.redis_url, decode_responses=True, socket_timeout=1, socket_connect_timeout=1
    )
    app.state.http = httpx.AsyncClient(base_url=settings.api_url)
    app.state.engine = AlertEngine(["api", "worker", "postgres", "redis"])
    app.state.notifier = Notifier(settings.alert_topic_arn, log)
    app.state.queue_depth = 0
    task = asyncio.create_task(monitor_loop(app))
    log.info("Monitor started")
    yield
    task.cancel()
    await app.state.http.aclose()


app = FastAPI(title="CloudSentry Monitor", version="1.0.0", lifespan=lifespan)


class Fault(BaseModel):
    service: Literal["api", "worker"]
    kind: Literal["latency", "errors", "db_pool", "crash", "stall"]
    seconds: int = Field(default=30, ge=5, le=faults.MAX_SECONDS)


class Traffic(BaseModel):
    count: int = Field(default=20, ge=1, le=100)


def require_chaos() -> None:
    if not settings.chaos_enabled:
        raise HTTPException(403, "failure testing is disabled in this environment")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/overview")
def overview() -> dict[str, object]:
    try:
        active = faults.active(app.state.redis)
    except redis.RedisError:
        active = []
    return {
        "services": [s.snapshot() for s in app.state.engine.services.values()],
        "incidents": app.state.engine.incident_list(),
        "faults": active,
        "queue_depth": app.state.queue_depth,
        "chaos_enabled": settings.chaos_enabled,
    }


@app.get("/api/logs")
def logs(service: str = "", level: str = "", limit: int = 100) -> list[dict[str, str]]:
    try:
        entries = app.state.redis.xrevrange(LOG_STREAM, count=1000)
    except redis.RedisError as exc:
        raise HTTPException(503, "log store unavailable") from exc
    rows = (fields for _, fields in entries)
    matches = [
        r
        for r in rows
        if (not service or r["service"] == service) and (not level or r["level"] == level)
    ]
    return matches[: max(1, min(limit, 500))]


@app.post("/api/faults", status_code=202)
def inject_fault(fault: Fault) -> dict[str, str]:
    require_chaos()
    try:
        faults.inject(app.state.redis, fault.service, fault.kind, fault.seconds)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except redis.RedisError as exc:
        raise HTTPException(503, "redis unavailable") from exc
    log.warning("Failure test started: %s %s", fault.service, fault.kind)
    return {"status": "injected"}


@app.delete("/api/faults", status_code=204)
def clear_faults() -> None:
    require_chaos()
    faults.clear(app.state.redis)
    log.info("Failure tests cleared")


@app.post("/api/traffic")
async def send_traffic(traffic: Traffic) -> dict[str, int]:
    require_chaos()

    async def place() -> bool:
        order = {"item": random.choice(ITEMS), "quantity": random.randint(1, 5)}
        try:
            return (await app.state.http.post("/orders", json=order, timeout=5)).status_code == 201
        except httpx.HTTPError:
            return False

    accepted = 0
    for start in range(0, traffic.count, 5):
        batch = [place() for _ in range(min(5, traffic.count - start))]
        accepted += sum(await asyncio.gather(*batch))
    return {"accepted": accepted, "failed": traffic.count - accepted}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


if Path(settings.static_dir).is_dir():
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="dashboard")
