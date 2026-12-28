import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: _env(
            "DATABASE_URL", "postgresql://sentry:sentry@localhost:5432/sentry"
        )
    )
    redis_url: str = field(default_factory=lambda: _env("REDIS_URL", "redis://localhost:6379/0"))
    api_url: str = field(default_factory=lambda: _env("API_URL", "http://localhost:8000"))
    probe_interval: float = field(default_factory=lambda: float(_env("PROBE_INTERVAL", "2")))
    chaos_enabled: bool = field(
        default_factory=lambda: _env("CHAOS_ENABLED", "true").lower() == "true"
    )
    alert_topic_arn: str = field(default_factory=lambda: _env("ALERT_TOPIC_ARN", ""))
    static_dir: str = field(default_factory=lambda: _env("STATIC_DIR", "dashboard/dist"))
