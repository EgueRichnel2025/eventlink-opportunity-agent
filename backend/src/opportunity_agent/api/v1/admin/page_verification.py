"""Protected project-owner routes for opportunity page inspection and human review."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from opportunity_agent.api.dependencies import (
    get_authenticated_actor,
    get_manage_opportunity_page_verifications,
)
from opportunity_agent.api.schemas.requests.page_verification import (
    OpportunityPageReviewRequest,
)
from opportunity_agent.api.schemas.responses.page_verification import (
    OpportunityPageReviewDecisionResponse,
    OpportunityPageVerificationListResponse,
    OpportunityPageVerificationResponse,
)
from opportunity_agent.application.contracts.commands import (
    list_opportunity_page_verifications,
    record_opportunity_page_review_decision,
)
from opportunity_agent.application.contracts.results import (
    ListOpportunityPageVerificationsResult,
    OpportunityPageVerificationHistoryItem,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernancePermissionDenied,
    SourceGovernanceTransitionDenied,
)
from opportunity_agent.application.use_cases.page_verification import (
    ManageOpportunityPageVerifications,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId

router = APIRouter(prefix="/api/v1/admin", tags=["opportunity-page-verification"])
ActorDependency = Annotated[AuthenticatedActor, Depends(get_authenticated_actor)]
ServiceDependency = Annotated[
    ManageOpportunityPageVerifications,
    Depends(get_manage_opportunity_page_verifications),
]


def _raise_admin_error(error: Exception) -> HTTPException:
    """Translate expected review failures to stable HTTP categories."""
    if isinstance(error, SourceGovernancePermissionDenied):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The authenticated principal cannot review opportunity pages.",
        )
    if isinstance(error, ApplicationResourceNotFound):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested page verification does not exist.",
        )
    if isinstance(error, SourceGovernanceTransitionDenied):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The page verification is not eligible for this review action.",
        )
    if isinstance(error, InvalidValueObject):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The page review input violates a validation rule.",
        )
    raise error


def _verification_response(
    item: OpportunityPageVerificationHistoryItem,
) -> OpportunityPageVerificationResponse:
    verification = item.verification
    latest = item.latest_review_decision
    return OpportunityPageVerificationResponse(
        verification_id=verification.verification_id,
        opportunity_id=verification.opportunity_id,
        opportunity_version=verification.opportunity_version,
        requested_url=verification.requested_url,
        destination_host=verification.destination_host,
        operator_source_id=verification.operator_source_id,
        page_source_item_id=verification.page_source_item_id,
        page_source_item_version=verification.page_source_item_version,
        status=verification.status,
        status_reason=verification.status_reason,
        observed_at=verification.observed_at,
        latest_review_decision=(
            OpportunityPageReviewDecisionResponse(
                decision_id=latest.decision_id,
                verification_id=latest.verification_id,
                decision=latest.decision,
                reviewer_reference=latest.reviewer_reference,
                rationale=latest.rationale,
                decided_at=latest.decided_at,
            )
            if latest is not None
            else None
        ),
    )


@router.get(
    "/opportunities/{opportunity_id}/page-verifications",
    response_model=OpportunityPageVerificationListResponse,
)
async def list_page_verifications(
    opportunity_id: UUID,
    actor: ActorDependency,
    service: ServiceDependency,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> OpportunityPageVerificationListResponse:
    """List machine observations and latest human review for one opportunity."""
    try:
        result: ListOpportunityPageVerificationsResult = await service.list_for_opportunity(
            list_opportunity_page_verifications.ListOpportunityPageVerificationsCommand(
                opportunity_id=EntityId(opportunity_id),
                actor=actor,
                limit=limit,
                offset=offset,
            )
        )
    except (SourceGovernancePermissionDenied, InvalidValueObject) as error:
        raise _raise_admin_error(error) from error
    return OpportunityPageVerificationListResponse(
        items=[_verification_response(item) for item in result.items]
    )


@router.post(
    "/page-verifications/{verification_id}/review",
    response_model=OpportunityPageReviewDecisionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def review_page_verification(
    verification_id: UUID,
    request: OpportunityPageReviewRequest,
    actor: ActorDependency,
    service: ServiceDependency,
) -> OpportunityPageReviewDecisionResponse:
    """Append an owner-authenticated human decision; machine fetches never confirm pages."""
    try:
        result = await service.record_review_decision(
            record_opportunity_page_review_decision.RecordOpportunityPageReviewDecisionCommand(
                verification_id=EntityId(verification_id),
                decision=request.decision,
                actor=actor,
                rationale=request.rationale,
            )
        )
    except (
        ApplicationResourceNotFound,
        SourceGovernancePermissionDenied,
        SourceGovernanceTransitionDenied,
        InvalidValueObject,
    ) as error:
        raise _raise_admin_error(error) from error
    decision = result.decision
    return OpportunityPageReviewDecisionResponse(
        decision_id=decision.decision_id,
        verification_id=decision.verification_id,
        decision=decision.decision,
        reviewer_reference=decision.reviewer_reference,
        rationale=decision.rationale,
        decided_at=decision.decided_at,
    )


__all__ = ["router"]
