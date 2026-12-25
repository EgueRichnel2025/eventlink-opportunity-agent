"""Read-only, evidence-backed evaluation of one retrieval candidate."""

from dataclasses import dataclass

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.opportunity_match_evaluation_status import (
    OpportunityMatchEvaluationStatus,
)


@dataclass(frozen=True, slots=True)
class EvaluateOpportunityMatchCandidateResult:
    """Suggested outcome and exact assertion basis; recording remains a separate action."""

    candidate: MatchCandidate
    status: OpportunityMatchEvaluationStatus
    suggested_outcome: MatchOutcome | None
    basis: tuple[MatchBasis, ...]
    rationale: str
    compared_source_item_count: int
