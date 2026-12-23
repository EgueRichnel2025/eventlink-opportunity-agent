"""Request one health probe for an explicitly configured source connector."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class CheckSourceConnectorHealthCommand:
    """Request one minimal health probe; the connector declares its scoped purpose."""

    source_id: EntityId


__all__ = ["CheckSourceConnectorHealthCommand"]
