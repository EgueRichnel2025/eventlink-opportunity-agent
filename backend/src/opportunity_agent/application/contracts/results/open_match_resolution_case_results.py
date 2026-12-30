"""Application result for the owner-only open identity case queue."""

from dataclasses import dataclass

from opportunity_agent.domain.matching.entities.opportunity_match_resolution_case import (
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.matching.value_objects.match_resolution_case_status import (
    MatchResolutionCaseStatus,
)

_OPEN_CASE_STATUSES = frozenset(
    {
        MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
        MatchResolutionCaseStatus.READY_FOR_REEVALUATION,
    }
)


@dataclass(frozen=True, slots=True)
class ListOpenMatchResolutionCasesResult:
    """One bounded page of unresolved cases awaiting evidence or reevaluation."""

    cases: tuple[OpportunityMatchResolutionCase, ...]
    total_count: int
    limit: int
    offset: int

    def __post_init__(self) -> None:
        if self.total_count < 0:
            raise ValueError("Open resolution case total count cannot be negative.")
        if self.limit < 1 or self.offset < 0:
            raise ValueError("Open resolution case pagination values are invalid.")
        if len(self.cases) > self.limit:
            raise ValueError("Open resolution case page exceeds its requested limit.")
        if any(case.status not in _OPEN_CASE_STATUSES for case in self.cases):
            raise ValueError("Open resolution case queue may contain waiting or ready cases only.")


__all__ = ["ListOpenMatchResolutionCasesResult"]
