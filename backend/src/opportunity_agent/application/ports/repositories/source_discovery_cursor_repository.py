"""Application-owned port for durable discovery pagination state."""

from typing import Protocol

from opportunity_agent.application.contracts.source_discovery_cursor import SourceDiscoveryCursor
from opportunity_agent.domain.shared.identifiers import EntityId


class SourceDiscoveryCursorRepository(Protocol):
    """Persist provider offsets independently for each source and query."""

    async def get_current(
        self, source_id: EntityId, query_fingerprint: str
    ) -> SourceDiscoveryCursor | None:
        """Return the latest successful page position for the source query."""
        ...

    async def advance(
        self,
        cursor: SourceDiscoveryCursor,
        *,
        expected_start_record_num: int,
        expected_cursor_token: str | None = None,
    ) -> None:
        """Advance only when the stored offset and opaque token still match."""
        ...


__all__ = ["SourceDiscoveryCursorRepository"]
