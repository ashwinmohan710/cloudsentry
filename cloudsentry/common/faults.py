"""Controlled failure injection. Every fault is a Redis key with a TTL, so it always expires."""

import redis

FAULTS: dict[str, tuple[str, ...]] = {
    "api": ("latency", "errors", "db_pool", "crash"),
    "worker": ("stall", "crash"),
}
MAX_SECONDS = 120


def key(service: str, kind: str) -> str:
    return f"cs:fault:{service}:{kind}"


def inject(client: redis.Redis, service: str, kind: str, seconds: int) -> None:
    if kind not in FAULTS.get(service, ()):
        raise ValueError(f"unknown fault {service}/{kind}")
    client.set(key(service, kind), "1", ex=max(1, min(seconds, MAX_SECONDS)))


def is_active(client: redis.Redis, service: str, kind: str) -> bool:
    try:
        return bool(client.exists(key(service, kind)))
    except redis.RedisError:
        return False


def consume(client: redis.Redis, service: str, kind: str) -> bool:
    """One-shot faults (crash) are removed as they fire, so a restart comes back clean."""
    try:
        return client.delete(key(service, kind)) == 1
    except redis.RedisError:
        return False


def active(client: redis.Redis) -> list[dict[str, object]]:
    found = []
    for service, kinds in FAULTS.items():
        for kind in kinds:
            ttl = client.ttl(key(service, kind))
            if ttl > 0:
                found.append({"service": service, "kind": kind, "seconds_left": ttl})
    return found


def clear(client: redis.Redis) -> None:
    client.delete(*[key(s, k) for s, kinds in FAULTS.items() for k in kinds])
