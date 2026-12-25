"""Input contract for synchronizing one durable identity-resolution case."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)


@dataclass(frozen=True, slots=True)
class SynchronizeOpportunityMatchResolutionCaseCommand:
    """Apply an evaluation to the case tied to its exact candidate snapshot pair."""

    evaluation: OpportunityMatchEvaluation
    occurred_at: datetime
    closure_rationale: str | None = None
