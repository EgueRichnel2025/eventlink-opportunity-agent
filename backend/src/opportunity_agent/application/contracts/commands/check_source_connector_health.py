"""Command for an explicitly authorized source connector health check."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class CheckSourceConnectorHealthCommand:
    """Request one health probe under a precisely approved purpose."""

    source_id: EntityId
    purpose: str = "source_health_monitoring"

    def __post_init__(self) -> None:
        normalized = self.purpose.strip()
        if not normalized or normalized == "*":
            raise ValueError("Health-check purpose must be explicit.")
        object.__setattr__(self, "purpose", normalized)
