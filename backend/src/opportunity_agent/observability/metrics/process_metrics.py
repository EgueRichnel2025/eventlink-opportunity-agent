"""Low-cardinality process-heartbeat and PostgreSQL pool metrics."""

import logging
from typing import Any, cast

from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from opportunity_agent.observability.metrics.api_metrics import ApiMetrics
from opportunity_agent.persistence.models.process_heartbeat import ProcessHeartbeatModel

logger = logging.getLogger(__name__)
_ALLOWED_ROLES = ("worker", "scheduler")


async def refresh_process_metrics(
    engine: AsyncEngine,
    metrics: ApiMetrics,
    *,
    max_overflow: int = 0,
) -> None:
    """Refresh process liveness and API pool stats without exporting instance identifiers."""
    metrics.process_heartbeat_active.clear()
    metrics.process_heartbeat_oldest_age_seconds.clear()
    metrics.process_heartbeat_database_available.set(0)
    for role in _ALLOWED_ROLES:
        metrics.process_heartbeat_active.labels(role=role).set(0)
        metrics.process_heartbeat_oldest_age_seconds.labels(role=role).set(0)

    try:
        async with engine.connect() as connection:
            active_rows = await connection.execute(
                select(
                    ProcessHeartbeatModel.role,
                    func.count(),
                    func.extract(
                        "epoch",
                        func.now() - func.min(ProcessHeartbeatModel.last_heartbeat_at),
                    ),
                )
                .where(
                    ProcessHeartbeatModel.stopped_at.is_(None),
                    ProcessHeartbeatModel.last_heartbeat_at
                    >= func.now() - text("INTERVAL '60 seconds'"),
                )
                .group_by(ProcessHeartbeatModel.role)
            )
            for role, active_count, oldest_age_seconds in active_rows:
                if role not in _ALLOWED_ROLES:
                    continue
                metrics.process_heartbeat_active.labels(role=role).set(int(active_count))
                metrics.process_heartbeat_oldest_age_seconds.labels(role=role).set(
                    max(0.0, float(oldest_age_seconds or 0.0))
                )
        metrics.process_heartbeat_database_available.set(1)
    except SQLAlchemyError as error:
        logger.warning(
            "Could not refresh process heartbeat metrics.",
            extra={"error_type": type(error).__name__},
        )

    try:
        pool = cast(Any, engine.pool)
        configured_size = int(pool.size())
        metrics.postgres_pool_connections.labels(state="configured").set(configured_size)
        metrics.postgres_pool_connections.labels(state="max_allowed").set(
            configured_size + max(0, max_overflow)
        )
        metrics.postgres_pool_connections.labels(state="checked_out").set(
            max(0, int(pool.checkedout()))
        )
        metrics.postgres_pool_connections.labels(state="checked_in").set(
            max(0, int(pool.checkedin()))
        )
        metrics.postgres_pool_connections.labels(state="overflow").set(max(0, int(pool.overflow())))
    except AttributeError, TypeError, ValueError:
        logger.debug("The API connection pool does not expose SQLAlchemy pool counters.")


__all__ = ["refresh_process_metrics"]
