"""Transaction boundary for storing one completed official provider page review."""

from types import TracebackType
from typing import Protocol, Self

from opportunity_agent.application.ports.repositories.official_page_review_repository import (
    OfficialPageReviewRepository,
)


class OfficialPageReviewUnitOfWork(Protocol):
    """Expose the append-only official page review repository."""

    @property
    def official_page_reviews(self) -> OfficialPageReviewRepository:
        """Repository for source-linked official page review records."""
        ...

    async def __aenter__(self) -> Self:
        """Begin the review persistence transaction."""
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Roll back unless the review record was committed."""
        ...

    async def commit(self) -> None:
        """Commit the official page review record."""
        ...
