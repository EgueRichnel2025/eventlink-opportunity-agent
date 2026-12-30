"""Read-only owner response schemas for unresolved identity matching cases."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.match_resolution_case_status import (
    MatchResolutionCaseStatus,
    MatchResolutionResumeCondition,
    MatchResolutionTriggerReason,
)
from opportunity_agent.domain.matching.value_objects.opportunity_match_evaluation_status import (
    OpportunityMatchEvaluationStatus,
)


class MatchResolutionCaseResponseModel(BaseModel):
    """Reject accidental serialization of internal persistence fields."""

    model_config = ConfigDict(extra="forbid")


class MatchResolutionEvidenceBasisResponse(MatchResolutionCaseResponseModel):
    """Evidence references and explanation supporting the current evaluation."""

    criterion: MatchCriterion
    assertion_ids: list[UUID]
    explanation: str


class MatchResolutionCaseItemResponse(MatchResolutionCaseResponseModel):
    """Current unresolved case plus its exact candidate and evaluation snapshot."""

    case_id: UUID
    source_item_id: UUID
    source_item_version: int
    opportunity_id: UUID
    opportunity_version: int
    current_evaluation_id: UUID
    status: MatchResolutionCaseStatus
    trigger_reason: MatchResolutionTriggerReason
    revision: int
    resume_condition: MatchResolutionResumeCondition | None
    opened_at: datetime
    updated_at: datetime
    evaluation_status: OpportunityMatchEvaluationStatus
    suggested_outcome: MatchOutcome | None
    evaluation_version: str
    evaluated_at: datetime
    rationale: str
    compared_source_item_count: int
    retrieval_methods: list[CandidateRetrievalMethod]
    retrieval_version: str
    retrieval_score: Decimal | None
    basis: list[MatchResolutionEvidenceBasisResponse]


class OpenMatchResolutionCaseItemResponse(MatchResolutionCaseItemResponse):
    """One case in the complete open queue, waiting or ready for reevaluation."""


class WaitingMatchResolutionCaseItemResponse(MatchResolutionCaseItemResponse):
    """One case in the legacy waiting-only queue."""


class OpenMatchResolutionCasesResponse(MatchResolutionCaseResponseModel):
    """Paginated owner view of waiting and ready unresolved identity questions."""

    items: list[OpenMatchResolutionCaseItemResponse]
    total_count: int
    limit: int
    offset: int


class WaitingMatchResolutionCasesResponse(MatchResolutionCaseResponseModel):
    """Paginated owner view of cases waiting specifically for new evidence."""

    items: list[WaitingMatchResolutionCaseItemResponse]
    total_count: int
    limit: int
    offset: int


__all__ = [
    "MatchResolutionCaseItemResponse",
    "MatchResolutionEvidenceBasisResponse",
    "OpenMatchResolutionCaseItemResponse",
    "OpenMatchResolutionCasesResponse",
    "WaitingMatchResolutionCaseItemResponse",
    "WaitingMatchResolutionCasesResponse",
]
