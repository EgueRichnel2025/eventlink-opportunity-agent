"""Protected HTTP routes for project-owner source governance decisions."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import AwareDatetime

from opportunity_agent.api.dependencies import (
    get_authenticated_actor,
    get_list_source_governance,
    get_list_source_governance_history,
)
from opportunity_agent.api.dependencies.source_governance import get_manage_source_governance
from opportunity_agent.api.schemas.requests.source_governance import (
    ApproveSourceRequest,
    RegisterSourceRequest,
    SourceGovernanceChangeRequest,
)
from opportunity_agent.api.schemas.responses.source_governance import (
    ApprovedUseResponse,
    AuthoritativeFieldGrantResponse,
    SourceGovernanceHistoryResponse,
    SourceGovernanceListItemResponse,
    SourceGovernanceListResponse,
    SourceGovernanceRevisionResponse,
    SourceOperationalStateResponse,
)
from opportunity_agent.application.contracts.commands.manage_source_governance import (
    ApproveSourceCommand,
    RegisterSourceCommand,
    RejectSourceCommand,
    RequestSourceReviewCommand,
    SuspendSourceCommand,
)
from opportunity_agent.application.contracts.queries.list_source_governance import (
    ListSourceGovernanceQuery,
)
from opportunity_agent.application.contracts.queries.list_source_governance_history import (
    ListSourceGovernanceHistoryQuery,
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
from opportunity_agent.application.use_cases.source_governance import (
    ListSourceGovernance,
    ListSourceGovernanceHistory,
    ManageSourceGovernance,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.authoritative_field_grant import (
    AuthoritativeFieldGrant,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
)

router = APIRouter(prefix="/api/v1/admin/sources", tags=["source-governance"])

ActorDependency = Annotated[AuthenticatedActor, Depends(get_authenticated_actor)]
ServiceDependency = Annotated[ManageSourceGovernance, Depends(get_manage_source_governance)]
ListServiceDependency = Annotated[
    ListSourceGovernance,
    Depends(get_list_source_governance),
]
HistoryServiceDependency = Annotated[
    ListSourceGovernanceHistory,
    Depends(get_list_source_governance_history),
]


def _translate_application_error(error: Exception) -> HTTPException:
    """Map expected application/domain failures without exposing internal details."""
    if isinstance(error, (SourceGovernancePermissionDenied, SourceGovernanceActorMismatch)):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "The authenticated principal is not allowed to access or change source governance."
            ),
        )
    if isinstance(error, ApplicationResourceNotFound):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested source does not exist.",
        )
    if isinstance(error, SourceGovernanceTransitionDenied):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The requested governance transition is not permitted.",
        )
    if isinstance(error, (InvalidValueObject, InvariantViolation)):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The governance decision violates a source-policy invariant.",
        )
    raise error


def _to_response(revision: SourceAuthorizationRevision) -> SourceGovernanceRevisionResponse:
    """Convert a persisted immutable revision into the public response contract."""
    # The exact domain type is inferred from the application result at call sites.
    authorization = revision.authorization
    scope = authorization.approved_scope
    approved_uses = None
    if scope is not None:
        approved_uses = [
            ApprovedUseResponse(
                access_method=use.access_method,
                operation=use.operation,
                content_type=use.content_type,
                purpose=use.purpose,
            )
            for use in sorted(
                scope.uses,
                key=lambda item: (
                    item.access_method.value,
                    item.operation.value,
                    item.content_type,
                    item.purpose,
                ),
            )
        ]
    return SourceGovernanceRevisionResponse(
        source_id=authorization.source_id,
        source_name=authorization.source_name,
        governance_status=authorization.governance_status,
        version=revision.version,
        recorded_at=revision.recorded_at,
        decided_by=revision.decided_by,
        change_reason=revision.change_reason,
        approved_uses=approved_uses,
        approved_hosts=sorted(authorization.approved_hosts),
        authoritative_fields=[
            AuthoritativeFieldGrantResponse(
                category=grant.category,
                field_path=grant.field_path,
                basis=grant.basis,
                basis_reference=grant.basis_reference,
            )
            for grant in sorted(
                authorization.authoritative_fields,
                key=lambda item: (
                    item.category,
                    item.field_path,
                    item.basis.value,
                    item.basis_reference,
                ),
            )
        ],
        policy_reference=authorization.policy_reference,
        policy_version=authorization.policy_version,
        reviewed_at=authorization.reviewed_at,
        review_due_at=authorization.review_due_at,
    )


@router.get(
    "",
    response_model=SourceGovernanceListResponse,
)
async def list_sources(
    actor: ActorDependency,
    service: ListServiceDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
    governance_status: Annotated[GovernanceStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(alias="q", max_length=120)] = None,
    review_due_before: AwareDatetime | None = None,
    operational_status: OperationalStatus | None = None,
    operational_observed_before: AwareDatetime | None = None,
) -> SourceGovernanceListResponse:
    """List current source decisions for the configured project owner only."""
    try:
        result = await service.execute(
            ListSourceGovernanceQuery(
                limit=limit,
                offset=offset,
                status=governance_status,
                search=search,
                review_due_before=review_due_before,
                operational_status=operational_status,
                operational_observed_before=operational_observed_before,
            ),
            actor=actor,
        )
    except SourceGovernancePermissionDenied as error:
        raise _translate_application_error(error) from error
    return SourceGovernanceListResponse(
        items=[
            SourceGovernanceListItemResponse(
                **_to_response(item.authorization).model_dump(),
                operational_state=(
                    SourceOperationalStateResponse(
                        status=item.operational_state.status,
                        version=item.operational_state.version,
                        observed_at=item.operational_state.observed_at,
                        observed_by=item.operational_state.observed_by,
                        change_reason=item.operational_state.change_reason,
                    )
                    if item.operational_state is not None
                    else None
                ),
            )
            for item in result.sources
        ],
        total_count=result.total_count,
        limit=result.limit,
        offset=result.offset,
    )


@router.get(
    "/{source_id}/history",
    response_model=SourceGovernanceHistoryResponse,
)
async def list_source_history(
    source_id: UUID,
    actor: ActorDependency,
    service: HistoryServiceDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000)] = 0,
) -> SourceGovernanceHistoryResponse:
    """Return immutable source decisions newest-first for the project owner."""
    try:
        result = await service.execute(
            ListSourceGovernanceHistoryQuery(
                source_id=EntityId(source_id),
                limit=limit,
                offset=offset,
            ),
            actor=actor,
        )
    except (ApplicationResourceNotFound, SourceGovernancePermissionDenied) as error:
        raise _translate_application_error(error) from error
    return SourceGovernanceHistoryResponse(
        source_id=source_id,
        items=[_to_response(revision) for revision in result.revisions],
        total_count=result.total_count,
        limit=result.limit,
        offset=result.offset,
    )


@router.post(
    "",
    response_model=SourceGovernanceRevisionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register_source(
    request: RegisterSourceRequest,
    actor: ActorDependency,
    service: ServiceDependency,
) -> SourceGovernanceRevisionResponse:
    """Register a source in REVIEW_REQUIRED; access remains denied until approval."""
    try:
        result = await service.register_source(
            RegisterSourceCommand(
                source_name=request.source_name,
                actor=actor,
                change_reason=request.change_reason,
            )
        )
    except (
        SourceGovernanceActorMismatch,
        SourceGovernancePermissionDenied,
        InvalidValueObject,
        InvariantViolation,
    ) as error:
        raise _translate_application_error(error) from error
    return _to_response(result.revision)


@router.post(
    "/{source_id}/approve",
    response_model=SourceGovernanceRevisionResponse,
)
async def approve_source(
    source_id: UUID,
    request: ApproveSourceRequest,
    actor: ActorDependency,
    service: ServiceDependency,
) -> SourceGovernanceRevisionResponse:
    """Approve only the exact method/operation/MIME/purpose tuples in the request."""
    try:
        scope = ApprovedScope(
            uses=frozenset(
                ApprovedUse(
                    access_method=use.access_method,
                    operation=use.operation,
                    content_type=use.content_type,
                    purpose=use.purpose,
                )
                for use in request.approved_uses
            )
        )
        result = await service.approve_source(
            ApproveSourceCommand(
                source_id=EntityId(source_id),
                actor=actor,
                approved_scope=scope,
                approved_hosts=frozenset(request.approved_hosts),
                authoritative_fields=frozenset(
                    AuthoritativeFieldGrant(
                        category=item.category,
                        field_path=item.field_path,
                        basis=item.basis,
                        basis_reference=item.basis_reference,
                    )
                    for item in request.authoritative_fields
                ),
                policy_reference=request.policy_reference,
                policy_version=request.policy_version,
                change_reason=request.change_reason,
                review_due_at=request.review_due_at,
            )
        )
    except (
        ApplicationResourceNotFound,
        SourceGovernanceActorMismatch,
        SourceGovernancePermissionDenied,
        SourceGovernanceTransitionDenied,
        InvalidValueObject,
        InvariantViolation,
    ) as error:
        raise _translate_application_error(error) from error
    return _to_response(result.revision)


@router.post(
    "/{source_id}/request-review",
    response_model=SourceGovernanceRevisionResponse,
)
async def request_source_review(
    source_id: UUID,
    request: SourceGovernanceChangeRequest,
    actor: ActorDependency,
    service: ServiceDependency,
) -> SourceGovernanceRevisionResponse:
    """Return a source to review-required status and stop new use."""
    try:
        result = await service.request_review(
            RequestSourceReviewCommand(
                source_id=EntityId(source_id),
                actor=actor,
                change_reason=request.change_reason,
            )
        )
    except (
        ApplicationResourceNotFound,
        SourceGovernanceActorMismatch,
        SourceGovernancePermissionDenied,
        SourceGovernanceTransitionDenied,
    ) as error:
        raise _translate_application_error(error) from error
    return _to_response(result.revision)


@router.post(
    "/{source_id}/suspend",
    response_model=SourceGovernanceRevisionResponse,
)
async def suspend_source(
    source_id: UUID,
    request: SourceGovernanceChangeRequest,
    actor: ActorDependency,
    service: ServiceDependency,
) -> SourceGovernanceRevisionResponse:
    """Suspend a source without deleting its prior approval evidence."""
    try:
        result = await service.suspend_source(
            SuspendSourceCommand(
                source_id=EntityId(source_id),
                actor=actor,
                change_reason=request.change_reason,
            )
        )
    except (
        ApplicationResourceNotFound,
        SourceGovernanceActorMismatch,
        SourceGovernancePermissionDenied,
        SourceGovernanceTransitionDenied,
    ) as error:
        raise _translate_application_error(error) from error
    return _to_response(result.revision)


@router.post(
    "/{source_id}/reject",
    response_model=SourceGovernanceRevisionResponse,
)
async def reject_source(
    source_id: UUID,
    request: SourceGovernanceChangeRequest,
    actor: ActorDependency,
    service: ServiceDependency,
) -> SourceGovernanceRevisionResponse:
    """Reject a source; rejection is terminal in the current governance workflow."""
    try:
        result = await service.reject_source(
            RejectSourceCommand(
                source_id=EntityId(source_id),
                actor=actor,
                change_reason=request.change_reason,
            )
        )
    except (
        ApplicationResourceNotFound,
        SourceGovernanceActorMismatch,
        SourceGovernancePermissionDenied,
        SourceGovernanceTransitionDenied,
    ) as error:
        raise _translate_application_error(error) from error
    return _to_response(result.revision)


__all__ = ["router"]
