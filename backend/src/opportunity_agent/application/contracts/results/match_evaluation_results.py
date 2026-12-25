"""Result contract for recording an immutable candidate evidence evaluation."""

from dataclasses import dataclass

from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)


@dataclass(frozen=True, slots=True)
class RecordOpportunityMatchEvaluationResult:
    """The durable evaluation and whether an equivalent record already existed."""

    evaluation: OpportunityMatchEvaluation
    already_recorded: bool = False
