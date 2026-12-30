"""Owner-only, read-only routes for operational Job History."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from opportunity_agent.api.dependencies import get_authenticated_actor
from opportunity_agent.api.dependencies.job_history import (
    get_job_history_detail_service,
    get_job_history_list_service,
)
from opportunity_agent.api.schemas.responses.job_history import (
    JobExecutionEventResponse,
    JobHistoryDetailResponse,
    JobHistoryListResponse,
    JobRunResponse,
)
from opportunity_agent.application.contracts.job_history import (
    JobExecutionEvent,
    JobRunRecord,
    JobStatus,
    JSONScalar,
)
from opportunity_agent.application.contracts.queries.get_job_history import GetJobHistoryQuery
from opportunity_agent.application.contracts.queries.list_job_history import ListJobHistoryQuery
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernancePermissionDenied,
)
from opportunity_agent.application.use_cases.job_history import GetJobHistory, ListJobHistory
from opportunity_agent.domain.shared.identifiers import EntityId

router = APIRouter(prefix="/api/v1/admin/job-history", tags=["job-history"])

ActorDependency = Annotated[AuthenticatedActor, Depends(get_authenticated_actor)]
ListServiceDependency = Annotated[ListJobHistory, Depends(get_job_history_list_service)]
DetailServiceDependency = Annotated[GetJobHistory, Depends(get_job_history_detail_service)]


def _run_response(run: JobRunRecord) -> JobRunResponse:
    """Map the application projection to its strict administrative response schema."""
    return JobRunResponse(
        job_id=UUID(str(run.job_id)),
        job_type=run.job_type,
        trigger_type=run.trigger_type,
        status=run.status,
        component=run.component,
        operation=run.operation,
        source_id=None if run.source_id is None else UUID(str(run.source_id)),
        parent_job_id=(None if run.parent_job_id is None else UUID(str(run.parent_job_id))),
        correlation_id=run.correlation_id,
        trace_id=run.trace_id,
        attempt_count=run.attempt_count,
        last_event_sequence=run.last_event_sequence,
        last_error_code=run.last_error_code,
        last_error_category=run.last_error_category,
        result_summary=run.result_summary,
        created_at=run.created_at,
        started_at=run.started_at,
        finished_at=run.finished_at,
        updated_at=run.updated_at,
    )


def _event_response(event: JobExecutionEvent) -> JobExecutionEventResponse:
    """Map one immutable event without exposing database metadata."""
    if event.sequence is None:
        raise RuntimeError("Persisted job-history event is missing its sequence.")
    return JobExecutionEventResponse(
        event_id=UUID(str(event.event_id)),
        job_id=UUID(str(event.job_id)),
        sequence=event.sequence,
        job_type=event.job_type,
        event_type=event.event_type,
        occurred_at=event.occurred_at,
        component=event.component,
        operation=event.operation,
        status=event.status,
        trigger=event.trigger,
        source_id=None if event.source_id is None else UUID(str(event.source_id)),
        parent_job_id=(None if event.parent_job_id is None else UUID(str(event.parent_job_id))),
        correlation_id=event.correlation_id,
        trace_id=event.trace_id,
        duration_ms=event.duration_ms,
        error_code=event.error_code,
        error_category=event.error_category,
        details=cast(dict[str, JSONScalar], event.details),
    )


def _translate_error(error: Exception) -> HTTPException:
    """Map authorization and lookup failures without leaking internal identifiers."""
    if isinstance(error, SourceGovernancePermissionDenied):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The authenticated principal is not allowed to access job history.",
        )
    if isinstance(error, ApplicationResourceNotFound):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested job does not exist.",
        )
    raise error


@router.get("", response_model=JobHistoryListResponse)
async def list_job_history(
    actor: ActorDependency,
    service: ListServiceDependency,
    response: Response,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
    job_status: Annotated[JobStatus | None, Query(alias="status")] = None,
    job_type: Annotated[str | None, Query(max_length=120)] = None,
) -> JobHistoryListResponse:
    """List newest operational jobs for the configured project owner only."""
    response.headers["Cache-Control"] = "no-store"
    try:
        result = await service.execute(
            ListJobHistoryQuery(
                limit=limit,
                offset=offset,
                status=job_status,
                job_type=job_type,
            ),
            actor=actor,
        )
    except (SourceGovernancePermissionDenied, ApplicationResourceNotFound) as error:
        raise _translate_error(error) from error
    return JobHistoryListResponse(
        items=[_run_response(job) for job in result.jobs],
        total_count=result.total_count,
        limit=result.limit,
        offset=result.offset,
    )


@router.get("/{job_id}", response_model=JobHistoryDetailResponse)
async def get_job_history(
    job_id: UUID,
    actor: ActorDependency,
    service: DetailServiceDependency,
    response: Response,
    event_limit: Annotated[int, Query(ge=1, le=200)] = 100,
    event_offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> JobHistoryDetailResponse:
    """Return one job summary and its ordered lifecycle timeline to the owner."""
    response.headers["Cache-Control"] = "no-store"
    try:
        result = await service.execute(
            GetJobHistoryQuery(
                job_id=EntityId(job_id),
                event_limit=event_limit,
                event_offset=event_offset,
            ),
            actor=actor,
        )
    except (SourceGovernancePermissionDenied, ApplicationResourceNotFound) as error:
        raise _translate_error(error) from error
    return JobHistoryDetailResponse(
        job=_run_response(result.job),
        events=[_event_response(event) for event in result.events],
        event_limit=result.event_limit,
        event_offset=result.event_offset,
    )


__all__ = ["router"]
