"""Application result for autonomous match-resolution case synchronization."""

from dataclasses import dataclass

from opportunity_agent.domain.matching.entities.opportunity_match_resolution_case import (
    OpportunityMatchResolutionCase,
)


@dataclass(frozen=True, slots=True)
class SynchronizeOpportunityMatchResolutionCaseResult:
    """The updated case, or None when the evaluation does not require a case."""

    case: OpportunityMatchResolutionCase | None
