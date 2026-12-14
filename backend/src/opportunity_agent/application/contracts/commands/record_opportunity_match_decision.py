"""Input contract for recording an evidence-backed pair decision."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class RecordOpportunityMatchDecisionCommand:
    """Request to record a decision after loading the pair's active constraints."""

    opportunity_a_id: EntityId
    opportunity_b_id: EntityId
    outcome: MatchOutcome
    basis: tuple[MatchBasis, ...]
    rationale: str
    requested_by: str
    authority: DecisionAuthority
    decided_at: datetime
    similarity_score: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "basis", tuple(self.basis))
