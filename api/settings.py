"""Configuration from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def normalize_db_url(url: str) -> str:
    """Use the psycopg 3 driver for Postgres URLs (``postgres://`` is common on hosts)."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def _env_float(name: str, default: float) -> float:
    return float(os.environ.get(name, default))


def _env_bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Runtime settings.

    Attributes:
        database_url: SQLAlchemy URL (SQLite by default, Postgres in Docker/production).
        max_time_budget: upper bound for any agent think time (seconds).
        default_time_budget: think time when a request does not specify one.
        max_iterations: if set, the agent uses this iteration budget instead of time
            (fast, deterministic tests).
        executor: ``thread`` (default) or ``process`` pool for the CPU-bound search.
        run_migrations: apply Alembic migrations at startup.
    """

    database_url: str = "sqlite:///./bluehex.db"
    max_time_budget: float = 5.0
    default_time_budget: float = 1.0
    max_iterations: int | None = None
    executor: str = "thread"
    run_migrations: bool = True
    cors_origins: list[str] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> Settings:
        """Build settings from ``DATABASE_URL`` and ``BLUEHEX_*`` variables."""
        iters = os.environ.get("BLUEHEX_MAX_ITERATIONS")
        origins = os.environ.get("BLUEHEX_CORS_ORIGINS", "")
        return cls(
            database_url=normalize_db_url(os.environ.get("DATABASE_URL", cls.database_url)),
            max_time_budget=_env_float("BLUEHEX_MAX_TIME_BUDGET", cls.max_time_budget),
            default_time_budget=_env_float("BLUEHEX_DEFAULT_TIME_BUDGET", cls.default_time_budget),
            max_iterations=int(iters) if iters else None,
            executor=os.environ.get("BLUEHEX_EXECUTOR", cls.executor),
            run_migrations=_env_bool("BLUEHEX_RUN_MIGRATIONS", cls.run_migrations),
            cors_origins=[o.strip() for o in origins.split(",") if o.strip()],
        )
