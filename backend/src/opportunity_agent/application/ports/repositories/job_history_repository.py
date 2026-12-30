"""Application-owned port for durable operational job history."""

from typing import Protocol

from opportunity_agent.application.contracts.job_history import (
    JobExecutionEvent,
    JobRunRecord,
    JobStatus,
)
from opportunity_agent.domain.shared.identifiers import EntityId


class JobHistoryRepository(Protocol):
    """Persist lifecycle observations and read bounded operational history."""

    async def append(self, event: JobExecutionEvent) -> bool:
        """Append one event atomically; return false for an identical event replay."""
        ...

    async def get_run(self, job_id: EntityId) -> JobRunRecord | None:
        """Return the current operational projection for one job."""
        ...

    async def list_runs(
        self,
        *,
        limit: int,
        offset: int,
        status: JobStatus | None = None,
        job_type: str | None = None,
    ) -> tuple[tuple[JobRunRecord, ...], int]:
        """Return a newest-first, bounded page and total count of matching jobs."""
        ...

    async def list_events(
        self,
        job_id: EntityId,
        *,
        limit: int,
        offset: int,
    ) -> tuple[JobExecutionEvent, ...]:
        """Return an ascending, bounded page of the job's immutable lifecycle events."""
        ...


__all__ = ["JobHistoryRepository"]
