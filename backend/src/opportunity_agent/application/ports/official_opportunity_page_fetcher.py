"""Port for bounded retrieval of an authorized public provider page."""

from typing import Protocol

from opportunity_agent.domain.official_verification.entities import OfficialPageSnapshot


class OfficialOpportunityPageFetcherPort(Protocol):
    """Fetch one candidate URL without following redirects or persisting HTML."""

    def validate_url(self, value: str) -> str:
        """Validate a public HTTPS destination before governance/network work."""
        ...

    async def fetch(self, url: str) -> OfficialPageSnapshot:
        """Retrieve a bounded HTML snapshot from the requested destination."""
        ...
