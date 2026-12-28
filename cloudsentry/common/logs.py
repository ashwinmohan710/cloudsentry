"""Structured JSON logging with a central copy in a capped Redis stream."""

import json
import logging
import sys
from datetime import datetime, timezone

import redis

LOG_STREAM = "cs:logs"
LOG_LIMIT = 2000


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str) -> None:
        super().__init__()
        self.service = service

    def fields(self, record: logging.LogRecord) -> dict[str, str]:
        return {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "service": self.service,
            "level": record.levelname,
            "message": record.getMessage(),
        }

    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(self.fields(record))


class RedisStreamHandler(logging.Handler):
    """Ships records to Redis. A Redis outage must never take a service down."""

    def __init__(self, client: redis.Redis, formatter: JsonFormatter) -> None:
        super().__init__()
        self.client = client
        self.json = formatter

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.client.xadd(
                LOG_STREAM, self.json.fields(record), maxlen=LOG_LIMIT, approximate=True
            )
        except redis.RedisError:
            pass


def setup_logging(service: str, redis_url: str) -> logging.Logger:
    formatter = JsonFormatter(service)
    stdout = logging.StreamHandler(sys.stdout)
    stdout.setFormatter(formatter)
    client = redis.Redis.from_url(
        redis_url, decode_responses=True, socket_timeout=0.5, socket_connect_timeout=0.5
    )
    logger = logging.getLogger(f"cloudsentry.{service}")
    logger.handlers = [stdout, RedisStreamHandler(client, formatter)]
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
