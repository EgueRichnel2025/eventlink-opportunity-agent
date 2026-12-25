"""Application result for a paginated source governance registry read."""

from dataclasses import dataclass

from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
)


@dataclass(frozen=True, slots=True)
class CurrentSourceRegistryItem:
    """Keep policy approval distinct from the latest technical availability."""

    authorization: SourceAuthorizationRevision
    operational_state: SourceOperationalState | None


@dataclass(frozen=True, slots=True)
class ListSourceGovernanceResult:
    """A stable page of current source decisions and its total matching count."""

    sources: tuple[CurrentSourceRegistryItem, ...]
    total_count: int
    limit: int
    offset: int

    def __post_init__(self) -> None:
        if self.total_count < 0:
            raise ValueError("Source registry total count cannot be negative.")
        if self.limit < 1 or self.offset < 0:
            raise ValueError("Source registry pagination values are invalid.")
        if len(self.sources) > self.limit:
            raise ValueError("Source registry page exceeds its requested limit.")


__all__ = ["CurrentSourceRegistryItem", "ListSourceGovernanceResult"]
