"""Transactional port for read/write access to operational job history."""

from types import TracebackType
from typing import Protocol, Self

from opportunity_agent.application.ports.repositories.job_history_repository import (
    JobHistoryRepository,
)


class JobHistoryUnitOfWork(Protocol):
    """Expose one repository inside a short-lived job-history transaction."""

    @property
    def job_history(self) -> JobHistoryRepository:
        """Repository for run summaries and ordered execution events."""
        ...

    async def __aenter__(self) -> Self:
        """Begin a transaction and expose its repositories."""
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the transaction, rolling back unless committed."""
        ...

    async def commit(self) -> None:
        """Commit pending job-history writes."""
        ...


__all__ = ["JobHistoryUnitOfWork"]
