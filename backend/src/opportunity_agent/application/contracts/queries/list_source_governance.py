"""Validated, owner-only query for the current source governance registry."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
)


@dataclass(frozen=True, slots=True)
class ListSourceGovernanceQuery:
    """Paginated request to inspect source authorization decisions."""

    limit: int = 50
    offset: int = 0
    status: GovernanceStatus | None = None
    search: str | None = None
    review_due_before: datetime | None = None
    operational_status: OperationalStatus | None = None
    operational_observed_before: datetime | None = None

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Source registry page size must be between 1 and 100.")
        if type(self.offset) is not int or not 0 <= self.offset <= 10_000:
            raise ValueError("Source registry offset must be between 0 and 10000.")
        if self.status is not None and type(self.status) is not GovernanceStatus:
            raise ValueError("Source registry status must be a declared governance status.")
        if (
            self.operational_status is not None
            and type(self.operational_status) is not OperationalStatus
        ):
            raise ValueError(
                "Source registry operational status must be a declared operational status."
            )
        if self.search is not None:
            normalized_search = self.search.strip()
            if len(normalized_search) > 120:
                raise ValueError("Source registry search must not exceed 120 characters.")
            object.__setattr__(self, "search", normalized_search or None)
        if self.review_due_before is not None and (
            self.review_due_before.tzinfo is None or self.review_due_before.utcoffset() is None
        ):
            raise ValueError("Source review cutoff must be timezone-aware.")
        if self.operational_observed_before is not None and (
            self.operational_observed_before.tzinfo is None
            or self.operational_observed_before.utcoffset() is None
        ):
            raise ValueError("Source operational observation cutoff must be timezone-aware.")


__all__ = ["ListSourceGovernanceQuery"]
