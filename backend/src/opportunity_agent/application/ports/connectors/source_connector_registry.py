"""Application port for resolving only operator-configured source connectors."""

from typing import Protocol

from opportunity_agent.application.ports.connectors.source_connector import SourceConnector
from opportunity_agent.domain.shared.identifiers import EntityId


class SourceConnectorRegistry(Protocol):
    """Resolve a registered source identifier to its fixed transport adapter."""

    @property
    def source_ids(self) -> tuple[EntityId, ...]:
        """Configured source identifiers, in a stable iteration order."""
        ...

    def get(self, source_id: EntityId) -> SourceConnector:
        """Return the preconfigured connector or raise a resource-not-found error."""
        ...


__all__ = ["SourceConnectorRegistry"]
