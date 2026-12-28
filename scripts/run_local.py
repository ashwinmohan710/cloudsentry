"""Run the whole stack without Docker, restarting any service that exits.

Uses an embedded PostgreSQL (pgserver) and a Redis-compatible server (fakeredis).
"""

import os
import signal
import subprocess
import sys
import tempfile
import threading
import time

import pgserver
from fakeredis import TcpFakeServer


def main() -> None:
    database = pgserver.get_server(os.path.join(tempfile.gettempdir(), "cloudsentry-pg"))
    cache = TcpFakeServer(("127.0.0.1", 6390), server_type="redis")
    threading.Thread(target=cache.serve_forever, daemon=True).start()

    env = os.environ | {
        "DATABASE_URL": database.get_uri(),
        "REDIS_URL": "redis://127.0.0.1:6390/0",
        "API_URL": "http://127.0.0.1:8700",
        "PYTHONPATH": os.getcwd(),
    }
    uvicorn = [sys.executable, "-m", "uvicorn", "--log-level", "warning", "--port"]
    commands = {
        "api": [*uvicorn, "8700", "cloudsentry.api.main:app"],
        "worker": [sys.executable, "-m", "cloudsentry.worker.main"],
        "monitor": [*uvicorn, "8090", "cloudsentry.monitor.main:app"],
    }
    processes = {name: subprocess.Popen(cmd, env=env) for name, cmd in commands.items()}
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    print("Dashboard: http://localhost:8090", flush=True)
    try:
        while True:
            time.sleep(1)
            for name, process in processes.items():
                if process.poll() is not None:
                    time.sleep(8)  # long enough for the monitor to record the outage
                    processes[name] = subprocess.Popen(commands[name], env=env)
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes.values():
            process.terminate()


if __name__ == "__main__":
    main()
