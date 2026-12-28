"""Background worker: takes queued orders and marks them fulfilled."""

import os
import signal
import threading

import psycopg
import redis

from cloudsentry.api.db import init_schema, make_pool
from cloudsentry.api.main import QUEUE
from cloudsentry.common import faults
from cloudsentry.common.config import Settings
from cloudsentry.common.logs import setup_logging

HEARTBEAT = "cs:worker:heartbeat"


def main() -> None:
    settings = Settings()
    log = setup_logging("worker", settings.redis_url)
    client = redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_timeout=3)
    pool = make_pool(settings.database_url, size=2)
    init_schema(pool)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    log.info("Worker started")

    while not stop.is_set():
        if faults.consume(client, "worker", "crash"):
            log.error("Injected crash: worker process exiting")
            os._exit(1)
        if faults.is_active(client, "worker", "stall"):
            stop.wait(0.5)
            continue
        order_id = None
        try:
            client.set(HEARTBEAT, "1", ex=6)
            item = client.brpop([QUEUE], timeout=1)
            if not item:
                continue
            order_id = item[1]
            stop.wait(0.15)  # simulated fulfilment work
            with pool.connection() as conn:
                conn.execute("UPDATE orders SET status = 'fulfilled' WHERE id = %s", (order_id,))
            log.info("Fulfilled order %s", order_id)
        except (redis.RedisError, psycopg.Error, TimeoutError) as exc:
            log.warning("Worker retrying after %s", type(exc).__name__)
            if order_id is not None:
                try:
                    client.rpush(QUEUE, order_id)
                except redis.RedisError:
                    log.error("Could not requeue order %s", order_id)
            stop.wait(1)
    pool.close()


if __name__ == "__main__":
    main()
