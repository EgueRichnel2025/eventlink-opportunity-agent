"""Explicit HTTP response contracts for a match-resolution case and audit history."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from opportunity_agent.api.schemas.responses.match_resolution_cases import (
    MatchResolutionCaseItemResponse,
    MatchResolutionCaseResponseModel,
    MatchResolutionEvidenceBasisResponse,
)
from opportunity_agent.domain.assertions import AssertionStatus, EvidenceLocatorKind
from opportunity_agent.domain.matching.entities.match_resolution_acquisition_attempt import (
    MatchResolutionAcquisitionOutcome,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.match_resolution_case_event_type import (
    MatchResolutionCaseEventType,
)
from opportunity_agent.domain.matching.value_objects.match_resolution_case_status import (
    MatchResolutionCaseStatus,
    MatchResolutionResumeCondition,
    MatchResolutionTriggerReason,
)
from opportunity_agent.domain.matching.value_objects.opportunity_match_evaluation_status import (
    OpportunityMatchEvaluationStatus,
)


class MatchResolutionEvidenceObservationResponse(BaseModel):
    """Exact localized observation captured from the immutable publication version."""

    model_config = ConfigDict(extra="forbid")

    evidence_id: UUID
    locator_kind: EvidenceLocatorKind
    locator: str
    quote: str | None
    observed_value: str
    captured_at: datetime


class MatchResolutionEvidenceSourceResponse(BaseModel):
    """Public provenance metadata for the exact publication version being cited."""

    model_config = ConfigDict(extra="forbid")

    source_id: UUID
    source_item_id: UUID
    source_item_version: int
    external_item_id: str | None
    canonical_url: str | None
    original_url: str
    connector_id: str
    title: str | None
    author_label: str | None
    content_type: str | None
    language_code: str | None
    retrieved_at: datetime
    published_at: date | datetime | None
    source_updated_at: date | datetime | None
    content_fingerprint: str | None


class MatchResolutionAssertionTraceResponse(BaseModel):
    """One extracted field value, confidence score and all exact supporting observations."""

    model_config = ConfigDict(extra="forbid")

    assertion_id: UUID
    field_path: str
    value: str | int | Decimal | bool | date | datetime | list[str]
    status: AssertionStatus
    confidence: Decimal
    inference_rule: str | None
    analyzer_version: str
    prompt_version: str
    schema_version: str
    extracted_at: datetime
    source: MatchResolutionEvidenceSourceResponse
    evidence: list[MatchResolutionEvidenceObservationResponse]


class MatchResolutionFieldAssessmentResponse(BaseModel):
    """Complete field outcome, including explicit absence or unresolved conflict."""

    model_config = ConfigDict(extra="forbid")

    field_path: str
    status: AssertionStatus
    reason: str | None
    analyzer_version: str
    prompt_version: str
    schema_version: str
    assessed_at: datetime
    assertion_ids: list[UUID]
    assertions: list[MatchResolutionAssertionTraceResponse]
    source: MatchResolutionEvidenceSourceResponse


class MatchResolutionHistoricalEvaluationResponse(BaseModel):
    """Complete immutable evaluation snapshot attached to one lifecycle revision."""

    model_config = ConfigDict(extra="forbid")

    evaluation_id: UUID
    source_item_id: UUID
    source_item_version: int
    opportunity_id: UUID
    opportunity_version: int
    retrieval_methods: list[CandidateRetrievalMethod]
    retrieval_version: str
    candidate_retrieved_at: datetime
    retrieval_score: Decimal | None
    status: OpportunityMatchEvaluationStatus
    suggested_outcome: MatchOutcome | None
    evaluation_version: str
    evaluated_at: datetime
    rationale: str
    compared_source_item_count: int
    basis: list[MatchResolutionEvidenceBasisResponse]
    assertions: list[MatchResolutionAssertionTraceResponse]
    field_assessments: list[MatchResolutionFieldAssessmentResponse]


class MatchResolutionCaseRevisionResponse(BaseModel):
    """One immutable lifecycle event and the evaluation that produced it."""

    model_config = ConfigDict(extra="forbid")

    revision_id: UUID
    case_id: UUID
    revision: int
    event_type: MatchResolutionCaseEventType
    evaluation_id: UUID
    status: MatchResolutionCaseStatus
    trigger_reason: MatchResolutionTriggerReason
    resume_condition: MatchResolutionResumeCondition | None
    closure_rationale: str | None
    occurred_at: datetime
    evaluation: MatchResolutionHistoricalEvaluationResponse


class MatchResolutionAcquisitionAttemptResponse(BaseModel):
    """Governed evidence acquisition metadata without raw query or source content."""

    model_config = ConfigDict(extra="forbid")

    attempt_id: UUID
    case_id: UUID
    case_revision: int
    source_id: UUID
    connector_id: str
    attempt_number: int
    started_at: datetime
    completed_at: datetime | None
    retry_at: datetime | None
    outcome: MatchResolutionAcquisitionOutcome | None
    result_count: int
    error_code: str | None


class MatchResolutionCaseDetailResponse(MatchResolutionCaseResponseModel):
    """Current case snapshot, paginated immutable revisions and acquisition attempts."""

    case: MatchResolutionCaseItemResponse
    current_assertions: list[MatchResolutionAssertionTraceResponse]
    current_field_assessments: list[MatchResolutionFieldAssessmentResponse]
    history: list[MatchResolutionCaseRevisionResponse]
    history_total_count: int
    history_limit: int
    history_offset: int
    acquisition_attempts: list[MatchResolutionAcquisitionAttemptResponse]
    acquisition_attempt_total_count: int
    attempt_limit: int
    attempt_offset: int


__all__ = [
    "MatchResolutionAcquisitionAttemptResponse",
    "MatchResolutionCaseDetailResponse",
    "MatchResolutionCaseRevisionResponse",
    "MatchResolutionEvidenceObservationResponse",
    "MatchResolutionEvidenceSourceResponse",
    "MatchResolutionFieldAssessmentResponse",
    "MatchResolutionAssertionTraceResponse",
    "MatchResolutionHistoricalEvaluationResponse",
]
