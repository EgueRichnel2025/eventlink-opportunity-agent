"""Transaction boundary for persisting source-versioned extraction assessments."""

from types import TracebackType
from typing import Protocol, Self

from opportunity_agent.application.ports.repositories.source_assertion_repository import (
    SourceAssertionRepository,
)


class SourceAssertionUnitOfWork(Protocol):
    """Atomically persist all field outcomes, claims, evidence, and their links."""

    @property
    def source_assertions(self) -> SourceAssertionRepository:
        """Repository for source-versioned assertion batches."""
        ...

    async def __aenter__(self) -> Self:
        """Begin the assertion persistence transaction."""
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Roll back unless the transaction was committed."""
        ...

    async def commit(self) -> None:
        """Commit the complete extraction batch."""
        ...
