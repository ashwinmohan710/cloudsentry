"""End-to-end check: place orders, break the worker, confirm detection and recovery."""

import sys
import time

import httpx

client = httpx.Client(
    base_url=sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8090", timeout=30
)


def wait_for(description, condition, seconds=60):
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            if condition(client.get("/api/overview").json()):
                print("ok:", description)
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    sys.exit(f"timed out waiting for: {description}")


def healthy(view):
    return all(s["status"] == "healthy" for s in view["services"])


wait_for("all services healthy", healthy)
result = client.post("/api/traffic", json={"count": 20}).json()
assert result == {"accepted": 20, "failed": 0}, result
print("ok: 20 orders accepted")
client.post(
    "/api/faults", json={"service": "worker", "kind": "stall", "seconds": 20}
).raise_for_status()
wait_for("worker incident opened", lambda v: any(i["service"] == "worker" for i in v["incidents"]))
wait_for(
    "worker incident resolved",
    lambda v: any(i["service"] == "worker" and i["resolved_at"] for i in v["incidents"]),
)
wait_for("all services healthy again", healthy)
