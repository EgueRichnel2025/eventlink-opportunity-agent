"""Best-effort PostgreSQL liveness heartbeats for worker and scheduler processes."""

from __future__ import annotations

import logging
import os
import threading
from datetime import UTC, datetime
from math import isfinite
from time import monotonic
from uuid import UUID, uuid4

from sqlalchemy import create_engine, delete, func, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine, make_url

from opportunity_agent.persistence.models.process_heartbeat import ProcessHeartbeatModel

logger = logging.getLogger(__name__)
_ALLOWED_ROLES = frozenset({"worker", "scheduler"})
_ALLOWED_SERVICES = frozenset({"opportunity-agent-worker", "opportunity-agent-scheduler"})


class ProcessHeartbeatReporter:
    """Publish a bounded process heartbeat without making monitoring a work dependency.

    A row is created per OS process instance. Heartbeat failures are logged by exception
    type only and retried on the next interval; they never stop a worker or scheduler.
    Rows older than 30 days are pruned once per process per day.
    """

    def __init__(
        self,
        *,
        database_url: str,
        service_name: str,
        role: str,
        interval_seconds: float = 15.0,
        cleanup_interval_seconds: float = 86_400.0,
    ) -> None:
        if role not in _ALLOWED_ROLES:
            raise ValueError("Process heartbeat role must be worker or scheduler.")
        if service_name not in _ALLOWED_SERVICES:
            raise ValueError("Process heartbeat service name is not supported.")
        expected_service = (
            "opportunity-agent-worker" if role == "worker" else "opportunity-agent-scheduler"
        )
        if service_name != expected_service:
            raise ValueError("Process heartbeat role and service name must match.")
        if (
            not isfinite(interval_seconds)
            or not isfinite(cleanup_interval_seconds)
            or interval_seconds < 1
            or cleanup_interval_seconds < 60
        ):
            raise ValueError("Heartbeat and cleanup intervals are below their safe minimums.")
        url = make_url(database_url)
        if url.drivername == "postgresql":
            url = url.set(drivername="postgresql+psycopg")
        if url.drivername != "postgresql+psycopg":
            raise ValueError("Process heartbeat persistence requires PostgreSQL Psycopg 3.")

        self._engine: Engine = create_engine(
            url,
            echo=False,
            hide_parameters=True,
            pool_pre_ping=True,
            pool_size=1,
            max_overflow=0,
            pool_timeout=5,
            pool_recycle=1800,
        )
        self._process_id: UUID = uuid4()
        self._service_name = service_name
        self._role = role
        self._pid = os.getpid()
        self._interval_seconds = interval_seconds
        self._cleanup_interval_seconds = cleanup_interval_seconds
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_cleanup_monotonic = 0.0
        self._started = False

    @property
    def process_id(self) -> UUID:
        """Return this reporter's opaque process-instance identifier."""
        return self._process_id

    def start(self) -> None:
        """Write an initial heartbeat and start the retrying background thread."""
        if self._started:
            return
        self._started = True
        self._write_heartbeat()
        self._thread = threading.Thread(
            target=self._run,
            name=f"{self._role}-heartbeat",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        """Stop refreshing and mark the process stopped after its work threads join."""
        if not self._started:
            self._engine.dispose()
            return
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=max(5.0, self._interval_seconds + 1.0))
        try:
            with self._engine.begin() as connection:
                connection.execute(
                    update(ProcessHeartbeatModel)
                    .where(ProcessHeartbeatModel.process_id == self._process_id)
                    .values(stopped_at=func.now(), last_heartbeat_at=func.now())
                )
        except Exception as error:  # Monitoring shutdown must not block service shutdown.
            logger.warning(
                "Could not mark process heartbeat as stopped.",
                extra={"role": self._role, "error_type": type(error).__name__},
            )
        finally:
            self._engine.dispose()
            self._started = False

    def _run(self) -> None:
        while not self._stop_event.wait(self._interval_seconds):
            self._write_heartbeat()

    def _write_heartbeat(self) -> None:
        now = datetime.now(UTC)
        statement = (
            insert(ProcessHeartbeatModel)
            .values(
                process_id=self._process_id,
                service_name=self._service_name,
                role=self._role,
                pid=self._pid,
                started_at=now,
                last_heartbeat_at=func.now(),
                stopped_at=None,
            )
            .on_conflict_do_update(
                index_elements=[ProcessHeartbeatModel.process_id],
                set_={
                    "last_heartbeat_at": func.now(),
                    "stopped_at": None,
                },
            )
        )
        try:
            with self._engine.begin() as connection:
                connection.execute(statement)
                monotonic_now = monotonic()
                if monotonic_now - self._last_cleanup_monotonic >= self._cleanup_interval_seconds:
                    connection.execute(
                        delete(ProcessHeartbeatModel).where(
                            ProcessHeartbeatModel.last_heartbeat_at
                            < func.now() - text("INTERVAL '30 days'")
                        )
                    )
                    self._last_cleanup_monotonic = monotonic_now
        except Exception as error:  # Monitoring failure must never prevent business processing.
            logger.warning(
                "Could not refresh process heartbeat.",
                extra={"role": self._role, "error_type": type(error).__name__},
            )


__all__ = ["ProcessHeartbeatReporter"]
