"""Repository contract for append-only official-provider page review records."""

from typing import Protocol

from opportunity_agent.domain.official_verification.entities import OfficialOpportunityPageReview


class OfficialPageReviewRepository(Protocol):
    """Persist review metadata, page fact evidence, and comparison outcomes."""

    async def add(self, review: OfficialOpportunityPageReview) -> None:
        """Append one immutable review; never store the raw HTML page."""
        ...
