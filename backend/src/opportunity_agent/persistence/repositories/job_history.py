"""PostgreSQL repository for serialized, idempotent job-history event writes."""

from typing import cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from opportunity_agent.application.contracts.job_history import (
    JobEventType,
    JobExecutionEvent,
    JobRunRecord,
    JobStatus,
    JSONScalar,
    JSONValue,
)
from opportunity_agent.application.ports.repositories.errors import RepositoryIdempotencyConflict
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.persistence.models.job_history import (
    JobExecutionEventModel,
    JobRunModel,
)

_TERMINAL_STATUSES = frozenset(
    {
        JobStatus.SUCCEEDED,
        JobStatus.PARTIALLY_SUCCEEDED,
        JobStatus.FAILED,
        JobStatus.CANCELLED,
        JobStatus.EXPIRED,
    }
)


def _uuid(value: EntityId | None) -> UUID | None:
    return None if value is None else cast(UUID, value)


def _run_record(model: JobRunModel) -> JobRunRecord:
    result_summary = (
        None if model.result_summary is None else cast(dict[str, JSONScalar], model.result_summary)
    )
    return JobRunRecord(
        job_id=EntityId(model.job_id),
        job_type=model.job_type,
        trigger_type=model.trigger_type,
        status=JobStatus(model.status),
        component=model.component,
        operation=model.operation,
        source_id=None if model.source_id is None else EntityId(model.source_id),
        parent_job_id=(None if model.parent_job_id is None else EntityId(model.parent_job_id)),
        correlation_id=model.correlation_id,
        trace_id=model.trace_id,
        attempt_count=model.attempt_count,
        last_event_sequence=model.last_event_sequence,
        last_error_code=model.last_error_code,
        last_error_category=model.last_error_category,
        result_summary=result_summary,
        created_at=model.created_at,
        started_at=model.started_at,
        finished_at=model.finished_at,
        updated_at=model.updated_at,
    )


def _event_record(model: JobExecutionEventModel) -> JobExecutionEvent:
    return JobExecutionEvent(
        event_id=EntityId(model.event_id),
        job_id=EntityId(model.job_id),
        job_type=model.job_type,
        event_type=JobEventType(model.event_type),
        occurred_at=model.occurred_at,
        component=model.component,
        operation=model.operation,
        status=JobStatus(model.status),
        sequence=model.sequence,
        trigger=model.trigger,
        source_id=None if model.source_id is None else EntityId(model.source_id),
        parent_job_id=(None if model.parent_job_id is None else EntityId(model.parent_job_id)),
        correlation_id=model.correlation_id,
        trace_id=model.trace_id,
        duration_ms=model.duration_ms,
        error_code=model.error_code,
        error_category=model.error_category,
        details=cast(dict[str, JSONValue], model.details_json),
        schema_version=model.schema_version,
    )


def _matches_event(model: JobExecutionEventModel, event: JobExecutionEvent) -> bool:
    """Compare every persisted field before accepting a repeated event identity."""
    return (
        model.job_id == _uuid(event.job_id)
        and model.job_type == event.job_type
        and model.event_type == event.event_type.value
        and model.occurred_at == event.occurred_at
        and model.component == event.component
        and model.operation == event.operation
        and model.status == event.status.value
        and model.trigger == event.trigger
        and model.source_id == _uuid(event.source_id)
        and model.parent_job_id == _uuid(event.parent_job_id)
        and model.correlation_id == event.correlation_id
        and model.trace_id == event.trace_id
        and model.duration_ms == event.duration_ms
        and model.error_code == event.error_code
        and model.error_category == event.error_category
        and model.details_json == event.details
        and model.schema_version == event.schema_version
    )


class SqlAlchemyJobHistoryRepository:
    """Append lifecycle events and maintain the latest summary in one transaction.

    The caller owns the AsyncSession transaction. Every append takes a short row lock
    on the job projection, assigns the next sequence and writes both records together.
    No network, broker wait or workflow execution belongs inside this transaction.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def append(self, event: JobExecutionEvent) -> bool:
        """Append one immutable event, safely treating identical redeliveries as no-ops."""
        job_id = cast(UUID, event.job_id)
        event_id = cast(UUID, event.event_id)
        occurred_at = event.occurred_at
        initial_started_at = occurred_at if event.event_type is JobEventType.STARTED else None
        initial_finished_at = occurred_at if event.status in _TERMINAL_STATUSES else None
        if initial_finished_at is not None and initial_started_at is None:
            initial_started_at = occurred_at

        initial_values = {
            "job_id": job_id,
            "job_type": event.job_type,
            "trigger_type": event.trigger or "unknown",
            "status": event.status.value,
            "component": event.component,
            "operation": event.operation,
            "source_id": _uuid(event.source_id),
            "parent_job_id": _uuid(event.parent_job_id),
            "correlation_id": event.correlation_id,
            "trace_id": event.trace_id,
            "attempt_count": 0,
            "last_event_sequence": 0,
            "last_error_code": event.error_code,
            "last_error_category": event.error_category,
            "result_summary": event.details if event.status in _TERMINAL_STATUSES else None,
            "created_at": occurred_at,
            "started_at": initial_started_at,
            "finished_at": initial_finished_at,
            "updated_at": occurred_at,
        }
        statement = (
            insert(JobRunModel)
            .values(**initial_values)
            .on_conflict_do_nothing(index_elements=[JobRunModel.job_id])
        )
        await self._session.execute(statement)

        run = await self._session.scalar(
            select(JobRunModel).where(JobRunModel.job_id == job_id).with_for_update()
        )
        if run is None:
            raise RuntimeError("Job run projection could not be acquired after insert.")
        if run.job_type != event.job_type:
            raise RepositoryIdempotencyConflict(
                "A job identifier cannot be reused for a different job type."
            )

        existing_event = await self._session.get(JobExecutionEventModel, event_id)
        if existing_event is not None:
            if not _matches_event(existing_event, event):
                raise RepositoryIdempotencyConflict(
                    "A job event identifier was reused with different event data."
                )
            return False

        sequence = run.last_event_sequence + 1
        self._session.add(
            JobExecutionEventModel(
                event_id=event_id,
                job_id=job_id,
                sequence=sequence,
                job_type=event.job_type,
                event_type=event.event_type.value,
                occurred_at=occurred_at,
                component=event.component,
                operation=event.operation,
                status=event.status.value,
                trigger=event.trigger,
                source_id=_uuid(event.source_id),
                parent_job_id=_uuid(event.parent_job_id),
                correlation_id=event.correlation_id,
                trace_id=event.trace_id,
                duration_ms=event.duration_ms,
                error_code=event.error_code,
                error_category=event.error_category,
                details_json=event.details,
                schema_version=event.schema_version,
            )
        )

        run.status = event.status.value
        run.component = event.component
        run.operation = event.operation
        run.source_id = _uuid(event.source_id) or run.source_id
        run.parent_job_id = _uuid(event.parent_job_id) or run.parent_job_id
        # Preserve the originating trigger (scheduler/manual/API) across later worker
        # attempts; event.trigger describes the emitter for this individual event.
        if run.last_event_sequence == 0 and event.trigger is not None:
            run.trigger_type = event.trigger
        run.correlation_id = event.correlation_id or run.correlation_id
        run.trace_id = event.trace_id or run.trace_id
        run.last_event_sequence = sequence
        run.updated_at = max(run.updated_at, occurred_at)
        if event.event_type is JobEventType.STARTED:
            run.attempt_count += 1
            if run.started_at is None:
                run.started_at = occurred_at
            # A redelivered Dramatiq message begins a new attempt on the same job.
            run.finished_at = None
            run.result_summary = None
        if event.status in _TERMINAL_STATUSES:
            if run.started_at is None:
                run.started_at = occurred_at
            run.finished_at = occurred_at
            run.result_summary = cast(dict[str, object], event.details)
            if event.status in (JobStatus.SUCCEEDED, JobStatus.PARTIALLY_SUCCEEDED):
                run.last_error_code = None
                run.last_error_category = None
            else:
                run.last_error_code = event.error_code
                run.last_error_category = event.error_category
        elif event.event_type in (JobEventType.QUEUED, JobEventType.RETRY_SCHEDULED):
            run.finished_at = None
            run.result_summary = None
        elif event.error_code is not None:
            run.last_error_code = event.error_code
            run.last_error_category = event.error_category

        await self._session.flush()
        return True

    async def get_run(self, job_id: EntityId) -> JobRunRecord | None:
        """Return one job projection without loading its event history."""
        model = await self._session.get(JobRunModel, _uuid(job_id))
        return None if model is None else _run_record(model)

    async def list_runs(
        self,
        *,
        limit: int,
        offset: int,
        status: JobStatus | None = None,
        job_type: str | None = None,
    ) -> tuple[tuple[JobRunRecord, ...], int]:
        """Return a bounded newest-first page and total count using stable ordering."""
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Job history limit must be between 1 and 100.")
        if type(offset) is not int or not 0 <= offset <= 10_000:
            raise ValueError("Job history offset must be between 0 and 10000.")
        conditions: list[ColumnElement[bool]] = []
        if status is not None:
            conditions.append(JobRunModel.status == status.value)
        if job_type is not None:
            if not job_type.strip() or len(job_type) > 120:
                raise ValueError("Job type filter must be non-empty and at most 120 characters.")
            conditions.append(JobRunModel.job_type == job_type)
        rows = await self._session.scalars(
            select(JobRunModel)
            .where(*conditions)
            .order_by(JobRunModel.updated_at.desc(), JobRunModel.job_id.desc())
            .limit(limit)
            .offset(offset)
        )
        total = await self._session.scalar(
            select(func.count()).select_from(JobRunModel).where(*conditions)
        )
        return tuple(_run_record(item) for item in rows), int(total or 0)

    async def list_events(
        self,
        job_id: EntityId,
        *,
        limit: int,
        offset: int,
    ) -> tuple[JobExecutionEvent, ...]:
        """Return the ordered event timeline for one job, with bounded pagination."""
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ValueError("Job event limit must be between 1 and 200.")
        if type(offset) is not int or not 0 <= offset <= 10_000:
            raise ValueError("Job event offset must be between 0 and 10000.")
        rows = await self._session.scalars(
            select(JobExecutionEventModel)
            .where(JobExecutionEventModel.job_id == _uuid(job_id))
            .order_by(JobExecutionEventModel.sequence.asc())
            .limit(limit)
            .offset(offset)
        )
        return tuple(_event_record(item) for item in rows)


__all__ = ["SqlAlchemyJobHistoryRepository"]
