"""Best-effort PostgreSQL Job History events for scheduled task publication."""

import asyncio
import logging
from datetime import UTC, datetime
from uuid import UUID

from opportunity_agent.application.contracts.job_history import (
    JobEventType,
    JobExecutionEvent,
    JobStatus,
    JSONValue,
)
from opportunity_agent.configuration import WorkerRuntimeSettings
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.repositories.job_history import (
    SqlAlchemyJobHistoryRepository,
)

logger = logging.getLogger(__name__)


class PostgresJobHistoryDispatchObserver:
    """Append QUEUED and publication-failure events without blocking task delivery."""

    def __init__(self, settings: WorkerRuntimeSettings | None = None) -> None:
        self._settings = settings or WorkerRuntimeSettings()

    def record_queued(
        self,
        *,
        job_id: str,
        job_type: str,
        operation: str,
        source_id: str | None,
    ) -> None:
        """Record the task occurrence before sending its message to RabbitMQ."""
        self._record(
            job_id=job_id,
            job_type=job_type,
            event_type=JobEventType.QUEUED,
            status=JobStatus.QUEUED,
            operation=operation,
            source_id=source_id,
        )

    def record_publish_failed(
        self,
        *,
        job_id: str,
        job_type: str,
        operation: str,
        source_id: str | None,
    ) -> None:
        """Close a scheduled occurrence when RabbitMQ rejects its publication."""
        self._record(
            job_id=job_id,
            job_type=job_type,
            event_type=JobEventType.FAILED,
            status=JobStatus.FAILED,
            operation=operation,
            source_id=source_id,
            error_code="RABBITMQ_PUBLISH_FAILED",
            error_category="message_delivery",
        )

    def record_skipped(
        self,
        *,
        job_type: str,
        operation: str,
        source_id: str | None,
        scheduled_at: datetime,
        reason_code: str,
    ) -> None:
        """Persist an occurrence skipped by APScheduler without creating a fake delivery."""
        self._record(
            job_id=str(new_entity_id()),
            job_type=job_type,
            event_type=JobEventType.EXPIRED,
            status=JobStatus.EXPIRED,
            operation=operation,
            source_id=source_id,
            error_code=reason_code,
            error_category="scheduler",
            details={"scheduled_at": scheduled_at.isoformat()},
        )

    def _record(
        self,
        *,
        job_id: str,
        job_type: str,
        event_type: JobEventType,
        status: JobStatus,
        operation: str,
        source_id: str | None,
        error_code: str | None = None,
        error_category: str | None = None,
        details: dict[str, JSONValue] | None = None,
    ) -> None:
        """Persist one event in its own short transaction, swallowing monitoring errors."""
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            logger.warning(
                "Skipped synchronous scheduler Job History write inside an active event loop.",
                extra={"job_id": job_id, "event_type": event_type.value},
            )
            return

        try:
            event = JobExecutionEvent(
                event_id=new_entity_id(),
                job_id=EntityId(UUID(job_id)),
                job_type=job_type,
                event_type=event_type,
                occurred_at=datetime.now(UTC),
                component="scheduler",
                operation=operation,
                status=status,
                trigger="apscheduler",
                source_id=(EntityId(UUID(source_id)) if source_id is not None else None),
                error_code=error_code,
                error_category=error_category,
                details=details or {},
            )
            asyncio.run(self._persist(event))
        except Exception as error:
            logger.warning(
                "Could not persist a scheduled Job History event.",
                extra={
                    "job_id": job_id,
                    "event_type": event_type.value,
                    "error_type": type(error).__name__,
                },
            )

    async def _persist(self, event: JobExecutionEvent) -> None:
        engine = create_postgres_async_engine(
            self._settings.require_database_url(),
            pool_settings=self._settings.create_pool_settings(),
        )
        try:
            session_factory = create_async_session_factory(engine)
            async with session_factory() as session, session.begin():
                await SqlAlchemyJobHistoryRepository(session).append(event)
        finally:
            await engine.dispose()


__all__ = ["PostgresJobHistoryDispatchObserver"]
