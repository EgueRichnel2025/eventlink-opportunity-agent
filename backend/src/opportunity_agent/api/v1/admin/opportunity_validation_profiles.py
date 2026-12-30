"""Protected HTTP routes for project-owner validation-profile decisions."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from opportunity_agent.api.dependencies import (
    get_authenticated_actor,
    get_list_opportunity_validation_profile_history,
    get_list_opportunity_validation_profiles,
    get_manage_opportunity_validation_profiles,
)
from opportunity_agent.api.schemas.requests.opportunity_validation_profiles import (
    CreateOpportunityValidationProfileRequest,
    OpportunityValidationProfileChangeRequest,
)
from opportunity_agent.api.schemas.responses.opportunity_validation_profiles import (
    OpportunityValidationProfileHistoryResponse,
    OpportunityValidationProfileListResponse,
    OpportunityValidationProfileRevisionResponse,
)
from opportunity_agent.application.contracts.commands import (
    ApproveOpportunityValidationProfileCommand,
    CreateOpportunityValidationProfileDraftCommand,
    RetireOpportunityValidationProfileCommand,
    SubmitOpportunityValidationProfileForReviewCommand,
)
from opportunity_agent.application.contracts.queries.list_opportunity_validation_profile_history import (  # noqa: E501
    ListOpportunityValidationProfileHistoryQuery,
)
from opportunity_agent.application.contracts.queries.list_opportunity_validation_profiles import (
    ListOpportunityValidationProfilesQuery,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernanceActorMismatch,
    SourceGovernancePermissionDenied,
    SourceGovernanceTransitionDenied,
)
from opportunity_agent.application.use_cases.opportunity_validation_profiles import (
    ListOpportunityValidationProfileHistory,
    ListOpportunityValidationProfiles,
    ManageOpportunityValidationProfiles,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)
from opportunity_agent.domain.validation.entities.opportunity_validation_rule_set import (
    OpportunityValidationRuleSet,
)
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)
from opportunity_agent.persistence.errors import (
    OpportunityValidationProfileConflict,
    PersistenceConcurrencyConflict,
    PersistenceResourceNotFound,
)

router = APIRouter(
    prefix="/api/v1/admin/opportunity-validation-profiles",
    tags=["opportunity-validation-profiles"],
)

ActorDependency = Annotated[AuthenticatedActor, Depends(get_authenticated_actor)]
ManageServiceDependency = Annotated[
    ManageOpportunityValidationProfiles,
    Depends(get_manage_opportunity_validation_profiles),
]
ListServiceDependency = Annotated[
    ListOpportunityValidationProfiles,
    Depends(get_list_opportunity_validation_profiles),
]
HistoryServiceDependency = Annotated[
    ListOpportunityValidationProfileHistory,
    Depends(get_list_opportunity_validation_profile_history),
]


def _translate_application_error(error: Exception) -> HTTPException:
    """Map expected application, domain and concurrency failures without leaking internals."""
    if isinstance(error, (SourceGovernancePermissionDenied, SourceGovernanceActorMismatch)):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The authenticated principal is not allowed to manage validation profiles.",
        )
    if isinstance(error, (ApplicationResourceNotFound, PersistenceResourceNotFound)):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested validation profile does not exist.",
        )
    if isinstance(
        error,
        (
            SourceGovernanceTransitionDenied,
            PersistenceConcurrencyConflict,
            OpportunityValidationProfileConflict,
        ),
    ):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested profile transition conflicts with the current registry state.",
        )
    if isinstance(error, (InvalidValueObject, InvariantViolation, ValueError)):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The validation profile violates a rule-definition or lifecycle invariant.",
        )
    raise error


def _to_response(
    revision: OpportunityValidationProfileRevision,
) -> OpportunityValidationProfileRevisionResponse:
    """Serialize one immutable profile revision and its exact field policy."""
    return OpportunityValidationProfileRevisionResponse(
        profile_id=revision.profile_id,
        revision=revision.revision,
        category=revision.rule_set.category,
        profile_version=revision.rule_set.version,
        context_key=revision.context_key,
        status=revision.status,
        required_fields=list(revision.rule_set.required_fields),
        critical_fields=list(revision.rule_set.critical_fields),
        recorded_at=revision.recorded_at,
        decided_by=revision.decided_by,
        change_reason=revision.change_reason,
        reviewed_at=revision.reviewed_at,
    )


@router.get(
    "",
    response_model=OpportunityValidationProfileListResponse,
)
async def list_profiles(
    actor: ActorDependency,
    service: ListServiceDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
    category: Annotated[str | None, Query(max_length=80)] = None,
    context_key: Annotated[str | None, Query(max_length=80)] = None,
    profile_status: Annotated[
        OpportunityValidationProfileStatus | None,
        Query(alias="status"),
    ] = None,
) -> OpportunityValidationProfileListResponse:
    """List the latest lifecycle revision for each profile identity, owner-only."""
    try:
        result = await service.execute(
            ListOpportunityValidationProfilesQuery(
                limit=limit,
                offset=offset,
                category=category,
                context_key=context_key,
                status=profile_status,
            ),
            actor=actor,
        )
    except (
        SourceGovernancePermissionDenied,
        InvalidValueObject,
        InvariantViolation,
        ValueError,
    ) as error:
        raise _translate_application_error(error) from error
    return OpportunityValidationProfileListResponse(
        items=[_to_response(profile) for profile in result.profiles],
        total_count=result.total_count,
        limit=result.limit,
        offset=result.offset,
    )


@router.get(
    "/{profile_id}/history",
    response_model=OpportunityValidationProfileHistoryResponse,
)
async def list_profile_history(
    profile_id: UUID,
    actor: ActorDependency,
    service: HistoryServiceDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000)] = 0,
) -> OpportunityValidationProfileHistoryResponse:
    """Return immutable lifecycle history for one profile identity, newest first."""
    try:
        result = await service.execute(
            ListOpportunityValidationProfileHistoryQuery(
                profile_id=EntityId(profile_id),
                limit=limit,
                offset=offset,
            ),
            actor=actor,
        )
    except (
        ApplicationResourceNotFound,
        SourceGovernancePermissionDenied,
        InvalidValueObject,
        InvariantViolation,
    ) as error:
        raise _translate_application_error(error) from error
    return OpportunityValidationProfileHistoryResponse(
        profile_id=profile_id,
        items=[_to_response(revision) for revision in result.revisions],
        total_count=result.total_count,
        limit=result.limit,
        offset=result.offset,
    )


@router.post(
    "",
    response_model=OpportunityValidationProfileRevisionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_profile_draft(
    request: CreateOpportunityValidationProfileRequest,
    actor: ActorDependency,
    service: ManageServiceDependency,
) -> OpportunityValidationProfileRevisionResponse:
    """Create a DRAFT profile; creation does not make it eligible for assessment."""
    try:
        rule_set = OpportunityValidationRuleSet(
            category=request.category,
            version=request.profile_version,
            required_fields=tuple(request.required_fields),
            critical_fields=tuple(request.critical_fields),
        )
        result = await service.create_draft(
            CreateOpportunityValidationProfileDraftCommand(
                rule_set=rule_set,
                context_key=request.context_key,
                actor=actor,
                change_reason=request.change_reason,
            )
        )
    except (
        SourceGovernanceActorMismatch,
        SourceGovernancePermissionDenied,
        InvalidValueObject,
        InvariantViolation,
        OpportunityValidationProfileConflict,
    ) as error:
        raise _translate_application_error(error) from error
    return _to_response(result.revision)


@router.post(
    "/{profile_id}/submit-for-review",
    response_model=OpportunityValidationProfileRevisionResponse,
)
async def submit_profile_for_review(
    profile_id: UUID,
    request: OpportunityValidationProfileChangeRequest,
    actor: ActorDependency,
    service: ManageServiceDependency,
) -> OpportunityValidationProfileRevisionResponse:
    """Submit a DRAFT to IN_REVIEW without making it selectable by the worker."""
    try:
        result = await service.submit_for_review(
            SubmitOpportunityValidationProfileForReviewCommand(
                profile_id=EntityId(profile_id),
                actor=actor,
                change_reason=request.change_reason,
            )
        )
    except (
        ApplicationResourceNotFound,
        SourceGovernanceActorMismatch,
        SourceGovernancePermissionDenied,
        InvalidValueObject,
        InvariantViolation,
        PersistenceConcurrencyConflict,
        PersistenceResourceNotFound,
        OpportunityValidationProfileConflict,
    ) as error:
        raise _translate_application_error(error) from error
    return _to_response(result.revision)


@router.post(
    "/{profile_id}/approve",
    response_model=OpportunityValidationProfileRevisionResponse,
)
async def approve_profile(
    profile_id: UUID,
    request: OpportunityValidationProfileChangeRequest,
    actor: ActorDependency,
    service: ManageServiceDependency,
) -> OpportunityValidationProfileRevisionResponse:
    """Approve only an IN_REVIEW profile and atomically retire its active predecessor."""
    try:
        result = await service.approve(
            ApproveOpportunityValidationProfileCommand(
                profile_id=EntityId(profile_id),
                actor=actor,
                change_reason=request.change_reason,
            )
        )
    except (
        ApplicationResourceNotFound,
        SourceGovernanceActorMismatch,
        SourceGovernancePermissionDenied,
        InvalidValueObject,
        InvariantViolation,
        PersistenceConcurrencyConflict,
        PersistenceResourceNotFound,
        OpportunityValidationProfileConflict,
    ) as error:
        raise _translate_application_error(error) from error
    return _to_response(result.revision)


@router.post(
    "/{profile_id}/retire",
    response_model=OpportunityValidationProfileRevisionResponse,
)
async def retire_profile(
    profile_id: UUID,
    request: OpportunityValidationProfileChangeRequest,
    actor: ActorDependency,
    service: ManageServiceDependency,
) -> OpportunityValidationProfileRevisionResponse:
    """Retire an approved profile while preserving all previous revisions."""
    try:
        result = await service.retire(
            RetireOpportunityValidationProfileCommand(
                profile_id=EntityId(profile_id),
                actor=actor,
                change_reason=request.change_reason,
            )
        )
    except (
        ApplicationResourceNotFound,
        SourceGovernanceActorMismatch,
        SourceGovernancePermissionDenied,
        InvalidValueObject,
        InvariantViolation,
        PersistenceConcurrencyConflict,
        PersistenceResourceNotFound,
        OpportunityValidationProfileConflict,
    ) as error:
        raise _translate_application_error(error) from error
    return _to_response(result.revision)


__all__ = ["router"]
