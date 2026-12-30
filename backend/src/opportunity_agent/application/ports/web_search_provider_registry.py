"""Application port for resolving only operator-configured Web search providers."""

from typing import Protocol

from opportunity_agent.application.ports.web_search_provider import WebSearchProvider
from opportunity_agent.domain.shared.identifiers import EntityId


class WebSearchProviderRegistry(Protocol):
    """Resolve a source ID to its single, explicitly configured search provider."""

    @property
    def source_ids(self) -> tuple[EntityId, ...]:
        """Configured source IDs in deterministic order."""
        ...

    def get(self, source_id: EntityId) -> WebSearchProvider:
        """Return the configured provider or raise ApplicationResourceNotFound."""
        ...


__all__ = ["WebSearchProviderRegistry"]
