"""Owner-only, read-only access to unresolved identity matching cases."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from opportunity_agent.api.dependencies import get_authenticated_actor
from opportunity_agent.api.dependencies.match_resolution_cases import (
    get_list_waiting_match_resolution_cases,
)
from opportunity_agent.api.schemas.responses.match_resolution_cases import (
    MatchResolutionEvidenceBasisResponse,
    WaitingMatchResolutionCaseItemResponse,
    WaitingMatchResolutionCasesResponse,
)
from opportunity_agent.application.contracts.queries.list_waiting_match_resolution_cases import (
    ListWaitingMatchResolutionCasesQuery,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import SourceGovernancePermissionDenied
from opportunity_agent.application.use_cases.source_item_matching import (
    ListWaitingMatchResolutionCases,
)

router = APIRouter(
    prefix="/api/v1/admin/match-resolution-cases",
    tags=["match-resolution-cases"],
)

ActorDependency = Annotated[AuthenticatedActor, Depends(get_authenticated_actor)]
ServiceDependency = Annotated[
    ListWaitingMatchResolutionCases,
    Depends(get_list_waiting_match_resolution_cases),
]


def _uuid(value: object) -> UUID:
    return UUID(str(value))


@router.get(
    "/waiting",
    response_model=WaitingMatchResolutionCasesResponse,
)
async def list_waiting_match_resolution_cases(
    actor: ActorDependency,
    service: ServiceDependency,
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
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The authenticated principal is not allowed to view match resolution cases.",
        ) from error

    items = []
    for case in result.cases:
        evaluation = case.current_evaluation
        candidate = evaluation.candidate
        items.append(
            WaitingMatchResolutionCaseItemResponse(
                case_id=_uuid(case.case_id),
                source_item_id=_uuid(candidate.source_item_id),
                source_item_version=candidate.source_item_version,
                opportunity_id=_uuid(candidate.opportunity_id),
                opportunity_version=candidate.opportunity_version.value,
                current_evaluation_id=_uuid(evaluation.evaluation_id),
                status=case.status,
                trigger_reason=case.trigger_reason,
                revision=case.revision,
                resume_condition=case.resume_condition,
                opened_at=case.opened_at,
                updated_at=case.updated_at,
                evaluation_status=evaluation.status,
                suggested_outcome=evaluation.suggested_outcome,
                evaluation_version=evaluation.evaluation_version,
                evaluated_at=evaluation.evaluated_at,
                rationale=evaluation.rationale,
                compared_source_item_count=evaluation.compared_source_item_count,
                retrieval_methods=sorted(candidate.retrieval_methods, key=lambda item: item.value),
                retrieval_version=candidate.retrieval_version,
                retrieval_score=candidate.retrieval_score,
                basis=[
                    MatchResolutionEvidenceBasisResponse(
                        criterion=item.criterion,
                        assertion_ids=[_uuid(identifier) for identifier in item.assertion_ids],
                        explanation=item.explanation,
                    )
                    for item in evaluation.basis
                ],
            )
        )
    return WaitingMatchResolutionCasesResponse(
        items=items,
        total_count=result.total_count,
        limit=result.limit,
        offset=result.offset,
    )


__all__ = ["router"]
