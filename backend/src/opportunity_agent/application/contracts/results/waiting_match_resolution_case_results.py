"""Application result for the owner-only unresolved identity case queue."""

from dataclasses import dataclass

from opportunity_agent.domain.matching.entities.opportunity_match_resolution_case import (
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.matching.value_objects.match_resolution_case_status import (
    MatchResolutionCaseStatus,
)


@dataclass(frozen=True, slots=True)
class ListWaitingMatchResolutionCasesResult:
    """One bounded page of cases waiting for relevant evidence changes."""

    cases: tuple[OpportunityMatchResolutionCase, ...]
    total_count: int
    limit: int
    offset: int

    def __post_init__(self) -> None:
        if self.total_count < 0:
            raise ValueError("Resolution case total count cannot be negative.")
        if self.limit < 1 or self.offset < 0:
            raise ValueError("Resolution case pagination values are invalid.")
        if len(self.cases) > self.limit:
            raise ValueError("Resolution case page exceeds its requested limit.")
        if any(
            case.status is not MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE for case in self.cases
        ):
            raise ValueError("Resolution case queue may contain waiting cases only.")


__all__ = ["ListWaitingMatchResolutionCasesResult"]
