"""Application port for bounded public opportunity-page inspection."""

from __future__ import annotations

from typing import Protocol

from opportunity_agent.domain.official_verification.entities import OfficialPageSnapshot


class OfficialOpportunityPageFetcherPort(Protocol):
    """Infrastructure contract for a bounded, read-only public HTML page fetcher."""

    async def fetch(self, url: str) -> OfficialPageSnapshot:
        """Fetch one URL and return a bounded observation without following redirects."""
        ...

    async def aclose(self) -> None:
        """Release the adapter resources when the inspection has completed."""
        ...


__all__ = ["OfficialOpportunityPageFetcherPort", "OfficialPageSnapshot"]
