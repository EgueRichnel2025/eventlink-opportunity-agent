"""Validated, owner-only query for the current source governance registry."""

from dataclasses import dataclass

from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
)


@dataclass(frozen=True, slots=True)
class ListSourceGovernanceQuery:
    """Paginated request to inspect source authorization decisions."""

    limit: int = 50
    offset: int = 0
    status: GovernanceStatus | None = None

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Source registry page size must be between 1 and 100.")
        if type(self.offset) is not int or not 0 <= self.offset <= 10_000:
            raise ValueError("Source registry offset must be between 0 and 10000.")
        if self.status is not None and type(self.status) is not GovernanceStatus:
            raise ValueError("Source registry status must be a declared governance status.")


__all__ = ["ListSourceGovernanceQuery"]
