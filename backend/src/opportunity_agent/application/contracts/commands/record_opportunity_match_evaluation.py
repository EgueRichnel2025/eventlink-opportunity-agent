"""Input contract for persisting one evidence evaluation."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.application.contracts.results.opportunity_match_evaluation_results import (
    EvaluateOpportunityMatchCandidateResult,
)


@dataclass(frozen=True, slots=True)
class RecordOpportunityMatchEvaluationCommand:
    """Record the read-only evaluator result as immutable, retry-safe history."""

    evaluation: EvaluateOpportunityMatchCandidateResult
    evaluated_at: datetime
    evaluation_version: str = "identity-evidence-v1"
