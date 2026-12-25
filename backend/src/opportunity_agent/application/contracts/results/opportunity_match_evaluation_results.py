"""Read-only, evidence-backed evaluation of one retrieval candidate."""

from dataclasses import dataclass
from enum import StrEnum

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome


class OpportunityMatchEvaluationStatus(StrEnum):
    """Evaluation status independent from the candidate's retrieval score."""

    DECISIVE_SAME = "decisive_same"
    DECISIVE_DISTINCT = "decisive_distinct"
    INTERNAL_CONFLICT = "internal_conflict"
    UNCERTAIN = "uncertain"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    STALE_CANDIDATE = "stale_candidate"


@dataclass(frozen=True, slots=True)
class EvaluateOpportunityMatchCandidateResult:
    """Suggested outcome and exact assertion basis; recording remains a separate action."""

    candidate: MatchCandidate
    status: OpportunityMatchEvaluationStatus
    suggested_outcome: MatchOutcome | None
    basis: tuple[MatchBasis, ...]
    rationale: str
    compared_source_item_count: int
