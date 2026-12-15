"""Immutable in-process registry of explicitly configured source adapters."""

from collections.abc import Iterable, Mapping
from types import MappingProxyType

from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.application.ports.connectors.source_connector import SourceConnector
from opportunity_agent.domain.shared.identifiers import EntityId


class StaticSourceConnectorRegistry:
    """Resolve source IDs against a fixed deployment-supplied connector set.

    The registry never accepts an endpoint from a command or performs discovery of
    connector URLs. Multiple sources may intentionally use the same adapter type.
    """

    def __init__(self, connectors: Iterable[SourceConnector] = ()) -> None:
        configured: dict[EntityId, SourceConnector] = {}
        for connector in connectors:
            source_id = connector.source_id
            if source_id in configured:
                raise ValueError("A source may have only one configured connector.")
            if not connector.connector_id.strip():
                raise ValueError("Configured connector identifiers must not be blank.")
            configured[source_id] = connector
        self._connectors: Mapping[EntityId, SourceConnector] = MappingProxyType(configured)

    def get(self, source_id: EntityId) -> SourceConnector:
        """Return only the adapter explicitly bound to this exact source ID."""
        connector = self._connectors.get(source_id)
        if connector is None:
            raise ApplicationResourceNotFound("source connector configuration", str(source_id))
        return connector

    async def aclose(self) -> None:
        """Close every configured adapter and its internally owned resources."""
        for connector in self._connectors.values():
            await connector.aclose()

    @property
    def source_ids(self) -> tuple[EntityId, ...]:
        """Configured source IDs in deterministic insertion order."""
        return tuple(self._connectors)


__all__ = ["StaticSourceConnectorRegistry"]
