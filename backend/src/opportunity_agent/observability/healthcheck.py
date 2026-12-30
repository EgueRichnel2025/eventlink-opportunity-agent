"""Docker healthcheck command backed by fresh PostgreSQL process heartbeats."""

from __future__ import annotations

import argparse
import logging
import sys

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url

from opportunity_agent.configuration import WorkerRuntimeSettings
from opportunity_agent.persistence.models.process_heartbeat import ProcessHeartbeatModel

logger = logging.getLogger(__name__)
_ROLE_SERVICES = {
    "worker": "opportunity-agent-worker",
    "scheduler": "opportunity-agent-scheduler",
}


def process_is_healthy(
    *,
    role: str,
    minimum_processes: int = 1,
    stale_after_seconds: int = 60,
    database_url: str | None = None,
) -> bool:
    """Return whether enough non-stopped processes have fresh database heartbeats."""
    if role not in _ROLE_SERVICES:
        raise ValueError("Process healthcheck role must be worker or scheduler.")
    if minimum_processes < 1 or stale_after_seconds < 10:
        raise ValueError("Healthcheck process count or stale threshold is below its safe minimum.")
    url_value = database_url or WorkerRuntimeSettings().require_database_url()
    url = make_url(url_value)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        raise ValueError("Process healthchecks require PostgreSQL Psycopg 3.")

    engine = create_engine(
        url,
        echo=False,
        hide_parameters=True,
        pool_pre_ping=True,
        pool_size=1,
        max_overflow=0,
        pool_timeout=3,
        pool_recycle=300,
    )
    try:
        statement = (
            select(func.count())
            .select_from(ProcessHeartbeatModel)
            .where(
                ProcessHeartbeatModel.role == role,
                ProcessHeartbeatModel.service_name == _ROLE_SERVICES[role],
                ProcessHeartbeatModel.stopped_at.is_(None),
                ProcessHeartbeatModel.last_heartbeat_at
                >= func.now() - text(f"INTERVAL '{stale_after_seconds} seconds'"),
            )
        )
        with engine.connect() as connection:
            active_processes = int(connection.scalar(statement) or 0)
        return active_processes >= minimum_processes
    finally:
        engine.dispose()


def main() -> int:
    """Run a role-scoped health probe and return a Docker-compatible exit status."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=sorted(_ROLE_SERVICES))
    parser.add_argument("minimum_processes", type=int, nargs="?", default=1)
    args = parser.parse_args()
    try:
        healthy = process_is_healthy(
            role=args.role,
            minimum_processes=args.minimum_processes,
        )
    except Exception as error:
        logger.warning(
            "Process heartbeat healthcheck failed.",
            extra={"role": args.role, "error_type": type(error).__name__},
        )
        return 1
    return 0 if healthy else 1


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    sys.exit(main())


__all__ = ["main", "process_is_healthy"]
