"""Owner-only, read-only access to unresolved identity matching cases."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from opportunity_agent.api.dependencies import get_authenticated_actor
from opportunity_agent.api.dependencies.match_resolution_cases import (
    get_list_open_match_resolution_cases,
    get_list_waiting_match_resolution_cases,
    get_match_resolution_case_detail,
)
from opportunity_agent.api.schemas.responses.match_resolution_case_detail import (
    MatchResolutionAcquisitionAttemptResponse,
    MatchResolutionAssertionTraceResponse,
    MatchResolutionCaseDetailResponse,
    MatchResolutionCaseRevisionResponse,
    MatchResolutionFieldAssessmentResponse,
    MatchResolutionHistoricalEvaluationResponse,
)
from opportunity_agent.api.schemas.responses.match_resolution_cases import (
    MatchResolutionCaseItemResponse,
    MatchResolutionEvidenceBasisResponse,
    OpenMatchResolutionCaseItemResponse,
    OpenMatchResolutionCasesResponse,
    WaitingMatchResolutionCaseItemResponse,
    WaitingMatchResolutionCasesResponse,
)
from opportunity_agent.application.contracts.queries.get_match_resolution_case_detail import (
    GetMatchResolutionCaseDetailQuery,
)
from opportunity_agent.application.contracts.queries.list_open_match_resolution_cases import (
    ListOpenMatchResolutionCasesQuery,
)
from opportunity_agent.application.contracts.queries.list_waiting_match_resolution_cases import (
    ListWaitingMatchResolutionCasesQuery,
)
from opportunity_agent.application.contracts.results.match_resolution_case_detail_results import (
    MatchResolutionCaseAssertionDetail,
    MatchResolutionCaseFieldAssessmentDetail,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import SourceGovernancePermissionDenied
from opportunity_agent.application.use_cases.source_item_matching import (
    GetMatchResolutionCaseDetail,
    ListOpenMatchResolutionCases,
    ListWaitingMatchResolutionCases,
)
from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)
from opportunity_agent.domain.matching.entities.opportunity_match_resolution_case import (
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.shared.identifiers import EntityId

router = APIRouter(
    prefix="/api/v1/admin/match-resolution-cases",
    tags=["match-resolution-cases"],
)

ActorDependency = Annotated[AuthenticatedActor, Depends(get_authenticated_actor)]
WaitingServiceDependency = Annotated[
    ListWaitingMatchResolutionCases,
    Depends(get_list_waiting_match_resolution_cases),
]
OpenServiceDependency = Annotated[
    ListOpenMatchResolutionCases,
    Depends(get_list_open_match_resolution_cases),
]
DetailServiceDependency = Annotated[
    GetMatchResolutionCaseDetail,
    Depends(get_match_resolution_case_detail),
]


def _uuid(value: object) -> UUID:
    return UUID(str(value))


def _case_item_payload(case: OpportunityMatchResolutionCase) -> dict[str, object]:
    """Map domain data to the explicit public response fields only."""
    evaluation = case.current_evaluation
    candidate = evaluation.candidate
    return {
        "case_id": _uuid(case.case_id),
        "source_item_id": _uuid(candidate.source_item_id),
        "source_item_version": candidate.source_item_version,
        "opportunity_id": _uuid(candidate.opportunity_id),
        "opportunity_version": candidate.opportunity_version.value,
        "current_evaluation_id": _uuid(evaluation.evaluation_id),
        "status": case.status,
        "trigger_reason": case.trigger_reason,
        "revision": case.revision,
        "resume_condition": case.resume_condition,
        "opened_at": case.opened_at,
        "updated_at": case.updated_at,
        "evaluation_status": evaluation.status,
        "suggested_outcome": evaluation.suggested_outcome,
        "evaluation_version": evaluation.evaluation_version,
        "evaluated_at": evaluation.evaluated_at,
        "rationale": evaluation.rationale,
        "compared_source_item_count": evaluation.compared_source_item_count,
        "retrieval_methods": sorted(candidate.retrieval_methods, key=lambda item: item.value),
        "retrieval_version": candidate.retrieval_version,
        "retrieval_score": candidate.retrieval_score,
        "basis": [
            MatchResolutionEvidenceBasisResponse(
                criterion=item.criterion,
                assertion_ids=[_uuid(identifier) for identifier in item.assertion_ids],
                explanation=item.explanation,
            )
            for item in evaluation.basis
        ],
    }


def _historical_evaluation_payload(
    evaluation: OpportunityMatchEvaluation,
    assertion_details: tuple[MatchResolutionCaseAssertionDetail, ...],
    field_assessment_details: tuple[MatchResolutionCaseFieldAssessmentDetail, ...],
) -> dict[str, object]:
    """Expose the exact immutable evaluation snapshot referenced by one audit revision."""
    candidate = evaluation.candidate
    return {
        "evaluation_id": _uuid(evaluation.evaluation_id),
        "source_item_id": _uuid(candidate.source_item_id),
        "source_item_version": candidate.source_item_version,
        "opportunity_id": _uuid(candidate.opportunity_id),
        "opportunity_version": candidate.opportunity_version.value,
        "retrieval_methods": sorted(candidate.retrieval_methods, key=lambda item: item.value),
        "retrieval_version": candidate.retrieval_version,
        "candidate_retrieved_at": candidate.retrieved_at,
        "retrieval_score": candidate.retrieval_score,
        "status": evaluation.status,
        "suggested_outcome": evaluation.suggested_outcome,
        "evaluation_version": evaluation.evaluation_version,
        "evaluated_at": evaluation.evaluated_at,
        "rationale": evaluation.rationale,
        "compared_source_item_count": evaluation.compared_source_item_count,
        "basis": [
            MatchResolutionEvidenceBasisResponse(
                criterion=item.criterion,
                assertion_ids=[_uuid(identifier) for identifier in item.assertion_ids],
                explanation=item.explanation,
            )
            for item in evaluation.basis
        ],
        "assertions": [
            MatchResolutionAssertionTraceResponse(**_assertion_trace_payload(item))
            for item in assertion_details
        ],
        "field_assessments": [
            MatchResolutionFieldAssessmentResponse(**_field_assessment_payload(item))
            for item in field_assessment_details
        ],
    }


def _assertion_trace_payload(
    detail: MatchResolutionCaseAssertionDetail,
) -> dict[str, object]:
    """Map a typed assertion and its exact source version into a safe API payload."""
    assertion = detail.assertion
    source = detail.source_item
    value = list(assertion.value) if isinstance(assertion.value, tuple) else assertion.value
    return {
        "assertion_id": _uuid(assertion.assertion_id),
        "field_path": assertion.field_path,
        "value": value,
        "status": assertion.status,
        "confidence": assertion.confidence,
        "inference_rule": assertion.inference_rule,
        "analyzer_version": assertion.analyzer_version,
        "prompt_version": assertion.prompt_version,
        "schema_version": assertion.schema_version,
        "extracted_at": assertion.extracted_at,
        "source": {
            "source_id": _uuid(source.identity.source_id),
            "source_item_id": _uuid(source.source_item_id),
            "source_item_version": source.version,
            "external_item_id": source.identity.external_item_id,
            "canonical_url": source.identity.canonical_url,
            "original_url": source.provenance.original_url,
            "connector_id": source.provenance.connector_id,
            "title": source.title,
            "author_label": source.author_label,
            "content_type": source.content_type,
            "language_code": source.language.value if source.language is not None else None,
            "retrieved_at": source.retrieved_at,
            "published_at": source.published_at,
            "source_updated_at": source.source_updated_at,
            "content_fingerprint": source.content_fingerprint,
        },
        "evidence": [
            {
                "evidence_id": _uuid(evidence.evidence_id),
                "locator_kind": evidence.locator.kind,
                "locator": evidence.locator.locator,
                "quote": evidence.locator.quote,
                "observed_value": evidence.observed_value,
                "captured_at": evidence.captured_at,
            }
            for evidence in assertion.evidence
        ],
    }


def _field_assessment_payload(
    detail: MatchResolutionCaseFieldAssessmentDetail,
) -> dict[str, object]:
    """Map one exact field outcome without exposing unnormalized source content."""
    field_assessment = detail.field_assessment
    source = detail.source_item
    return {
        "field_path": field_assessment.assessment.field_path,
        "status": field_assessment.assessment.status,
        "reason": field_assessment.assessment.reason,
        "analyzer_version": field_assessment.analyzer_version,
        "prompt_version": field_assessment.prompt_version,
        "schema_version": field_assessment.schema_version,
        "assessed_at": field_assessment.assessed_at,
        "assertion_ids": [
            _uuid(assertion.assertion_id) for assertion in field_assessment.assessment.assertions
        ],
        "assertions": [
            MatchResolutionAssertionTraceResponse(
                **_assertion_trace_payload(
                    MatchResolutionCaseAssertionDetail(
                        assertion=assertion,
                        source_item=source,
                    )
                )
            )
            for assertion in field_assessment.assessment.assertions
        ],
        "source": {
            "source_id": _uuid(source.identity.source_id),
            "source_item_id": _uuid(source.source_item_id),
            "source_item_version": source.version,
            "external_item_id": source.identity.external_item_id,
            "canonical_url": source.identity.canonical_url,
            "original_url": source.provenance.original_url,
            "connector_id": source.provenance.connector_id,
            "title": source.title,
            "author_label": source.author_label,
            "content_type": source.content_type,
            "language_code": source.language.value if source.language is not None else None,
            "retrieved_at": source.retrieved_at,
            "published_at": source.published_at,
            "source_updated_at": source.source_updated_at,
            "content_fingerprint": source.content_fingerprint,
        },
    }


def _raise_permission_denied(error: SourceGovernancePermissionDenied) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="The authenticated principal is not allowed to view match resolution cases.",
    )


@router.get(
    "/waiting",
    response_model=WaitingMatchResolutionCasesResponse,
)
async def list_waiting_match_resolution_cases(
    actor: ActorDependency,
    service: WaitingServiceDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> WaitingMatchResolutionCasesResponse:
    """List only waiting cases; the operation never starts evidence acquisition."""
    try:
        result = await service.execute(
            ListWaitingMatchResolutionCasesQuery(limit=limit, offset=offset),
            actor=actor,
        )
    except SourceGovernancePermissionDenied as error:
        raise _raise_permission_denied(error) from error

    return WaitingMatchResolutionCasesResponse(
        items=[
            WaitingMatchResolutionCaseItemResponse(**_case_item_payload(case))
            for case in result.cases
        ],
        total_count=result.total_count,
        limit=result.limit,
        offset=result.offset,
    )


@router.get(
    "/open",
    response_model=OpenMatchResolutionCasesResponse,
)
async def list_open_match_resolution_cases(
    actor: ActorDependency,
    service: OpenServiceDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> OpenMatchResolutionCasesResponse:
    """List waiting and ready cases without advancing matching or evidence work."""
    try:
        result = await service.execute(
            ListOpenMatchResolutionCasesQuery(limit=limit, offset=offset),
            actor=actor,
        )
    except SourceGovernancePermissionDenied as error:
        raise _raise_permission_denied(error) from error

    return OpenMatchResolutionCasesResponse(
        items=[
            OpenMatchResolutionCaseItemResponse(**_case_item_payload(case)) for case in result.cases
        ],
        total_count=result.total_count,
        limit=result.limit,
        offset=result.offset,
    )


@router.get(
    "/{case_id}",
    response_model=MatchResolutionCaseDetailResponse,
)
async def get_match_resolution_case_detail(
    case_id: UUID,
    actor: ActorDependency,
    service: DetailServiceDependency,
    history_limit: Annotated[int, Query(ge=1, le=100)] = 100,
    history_offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
    attempt_limit: Annotated[int, Query(ge=1, le=100)] = 100,
    attempt_offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> MatchResolutionCaseDetailResponse:
    """Read one exact case, its immutable lifecycle history and acquisition attempts."""
    try:
        result = await service.execute(
            GetMatchResolutionCaseDetailQuery(
                case_id=EntityId(case_id),
                history_limit=history_limit,
                history_offset=history_offset,
                attempt_limit=attempt_limit,
                attempt_offset=attempt_offset,
            ),
            actor=actor,
        )
    except SourceGovernancePermissionDenied as error:
        raise _raise_permission_denied(error) from error

    if result.case is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Match resolution case was not found.",
        )

    return MatchResolutionCaseDetailResponse(
        case=MatchResolutionCaseItemResponse(**_case_item_payload(result.case)),
        current_assertions=[
            MatchResolutionAssertionTraceResponse(**_assertion_trace_payload(item))
            for item in result.current_assertions
        ],
        current_field_assessments=[
            MatchResolutionFieldAssessmentResponse(**_field_assessment_payload(item))
            for item in result.current_field_assessments
        ],
        history=[
            MatchResolutionCaseRevisionResponse(
                revision_id=_uuid(item.revision_id),
                case_id=_uuid(item.case_id),
                revision=item.revision,
                event_type=item.event_type,
                evaluation_id=_uuid(item.evaluation_id),
                status=item.status,
                trigger_reason=item.trigger_reason,
                resume_condition=item.resume_condition,
                closure_rationale=item.closure_rationale,
                occurred_at=item.occurred_at,
                evaluation=MatchResolutionHistoricalEvaluationResponse(
                    **_historical_evaluation_payload(
                        evaluation, assertion_details, field_assessment_details
                    )
                ),
            )
            for item, evaluation, assertion_details, field_assessment_details in zip(
                result.revisions,
                result.revision_evaluations,
                result.revision_assertions,
                result.revision_field_assessments,
                strict=True,
            )
        ],
        history_total_count=result.total_revision_count,
        history_limit=result.history_limit,
        history_offset=result.history_offset,
        acquisition_attempts=[
            MatchResolutionAcquisitionAttemptResponse(
                attempt_id=_uuid(item.attempt_id),
                case_id=_uuid(item.case_id),
                case_revision=item.case_revision,
                source_id=_uuid(item.source_id),
                connector_id=item.connector_id,
                attempt_number=item.attempt_number,
                started_at=item.started_at,
                completed_at=item.completed_at,
                retry_at=item.retry_at,
                outcome=item.outcome,
                result_count=item.result_count,
                error_code=item.error_code,
            )
            for item in result.acquisition_attempts
        ],
        acquisition_attempt_total_count=result.total_acquisition_attempt_count,
        attempt_limit=result.attempt_limit,
        attempt_offset=result.attempt_offset,
    )


__all__ = ["router"]
