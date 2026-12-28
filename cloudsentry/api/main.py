"""Orders API: the workload that CloudSentry watches."""

import asyncio
import os
import random
import threading
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import psycopg
import redis
from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from psycopg_pool import PoolTimeout
from pydantic import BaseModel, Field

from cloudsentry.api.db import init_schema, make_pool
from cloudsentry.common import faults
from cloudsentry.common.config import Settings
from cloudsentry.common.logs import setup_logging

QUEUE = "cs:orders"
REQUESTS = Counter("api_requests_total", "HTTP requests", ["path", "status"])
LATENCY = Histogram("api_request_seconds", "Request latency", ["path"])

settings = Settings()
log = setup_logging("api", settings.redis_url)


class NewOrder(BaseModel):
    item: str = Field(min_length=1, max_length=80)
    quantity: int = Field(ge=1, le=1000)


async def watch_for_crash(client: redis.Redis) -> None:
    while True:
        await asyncio.sleep(0.5)
        if faults.consume(client, "api", "crash"):
            log.error("Injected crash: api process exiting")
            os._exit(1)


def exhaust_pool(app: FastAPI) -> None:
    """While the db_pool fault is active, hold every pooled connection."""
    pool, client, held = app.state.pool, app.state.redis, []
    while not app.state.stopping.is_set():
        if faults.is_active(client, "api", "db_pool"):
            if len(held) < pool.max_size:
                try:
                    held.append(pool.getconn(timeout=0.5))
                    continue
                except PoolTimeout:
                    pass
        else:
            while held:
                pool.putconn(held.pop())
        app.state.stopping.wait(0.5)
    while held:
        pool.putconn(held.pop())


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.pool = make_pool(settings.database_url)
    app.state.redis = redis.Redis.from_url(
        settings.redis_url, decode_responses=True, socket_timeout=1, socket_connect_timeout=1
    )
    init_schema(app.state.pool)
    app.state.stopping = threading.Event()
    holder = threading.Thread(target=exhaust_pool, args=(app,), daemon=True)
    holder.start()
    crash = asyncio.create_task(watch_for_crash(app.state.redis))
    log.info("API started")
    yield
    crash.cancel()
    app.state.stopping.set()
    holder.join(timeout=2)
    app.state.pool.close()


app = FastAPI(title="CloudSentry Orders API", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def observe(request: Request, call_next):  # type: ignore[no-untyped-def]
    started = time.perf_counter()
    client = request.app.state.redis
    path = request.url.path
    if path != "/metrics" and faults.is_active(client, "api", "latency"):
        await asyncio.sleep(random.uniform(0.7, 1.2))
    if path != "/metrics" and faults.is_active(client, "api", "errors"):
        response = Response('{"detail":"injected failure"}', 500, media_type="application/json")
    else:
        response = await call_next(request)
    route = request.scope.get("route")
    label = route.path if route else "unmatched"
    REQUESTS.labels(label, response.status_code).inc()
    LATENCY.labels(label).observe(time.perf_counter() - started)
    return response


@app.get("/health")
def health(response: Response) -> dict[str, object]:
    checks = {"postgres": "ok", "redis": "ok"}
    try:
        with app.state.pool.connection(timeout=0.8) as conn:
            conn.execute("SELECT 1")
    except (psycopg.Error, PoolTimeout):
        checks["postgres"] = "unavailable"
    try:
        app.state.redis.ping()
    except redis.RedisError:
        checks["redis"] = "unavailable"
    healthy = all(v == "ok" for v in checks.values())
    response.status_code = 200 if healthy else 503
    return {"status": "ok" if healthy else "degraded", "checks": checks}


@app.post("/orders", status_code=201)
def create_order(order: NewOrder) -> dict[str, object]:
    try:
        with app.state.pool.connection() as conn:
            row = conn.execute(
                "INSERT INTO orders (item, quantity) VALUES (%s, %s) RETURNING id, status",
                (order.item, order.quantity),
            ).fetchone()
        app.state.redis.lpush(QUEUE, row["id"])
    except (psycopg.Error, PoolTimeout, redis.RedisError) as exc:
        log.error("Order rejected: %s", type(exc).__name__)
        raise HTTPException(503, "order service temporarily unavailable") from exc
    return row


@app.get("/orders")
def list_orders() -> list[dict[str, object]]:
    try:
        with app.state.pool.connection() as conn:
            return conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 50").fetchall()
    except (psycopg.Error, PoolTimeout) as exc:
        raise HTTPException(503, "database unavailable") from exc


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
