"""Explicit owner-only response schemas for operational Job History."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from opportunity_agent.application.contracts.job_history import JobEventType, JobStatus


class JobHistoryResponseModel(BaseModel):
    """Forbid accidental exposure of persistence-only columns or internals."""

    model_config = ConfigDict(extra="forbid")


class JobRunResponse(JobHistoryResponseModel):
    """Current operational summary for one background job."""

    job_id: UUID
    job_type: str
    trigger_type: str
    status: JobStatus
    component: str
    operation: str
    source_id: UUID | None
    parent_job_id: UUID | None
    correlation_id: str | None
    trace_id: str | None
    attempt_count: int
    last_event_sequence: int
    last_error_code: str | None
    last_error_category: str | None
    result_summary: dict[str, str | int | float | bool | None] | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    updated_at: datetime


class JobExecutionEventResponse(JobHistoryResponseModel):
    """One immutable, ordered job lifecycle event."""

    event_id: UUID
    job_id: UUID
    sequence: int
    job_type: str
    event_type: JobEventType
    occurred_at: datetime
    component: str
    operation: str
    status: JobStatus
    trigger: str | None
    source_id: UUID | None
    parent_job_id: UUID | None
    correlation_id: str | None
    trace_id: str | None
    duration_ms: int | None
    error_code: str | None
    error_category: str | None
    details: dict[str, str | int | float | bool | None]


class JobHistoryListResponse(JobHistoryResponseModel):
    """Newest-first page of jobs matching optional status/type filters."""

    items: list[JobRunResponse]
    total_count: int
    limit: int
    offset: int


class JobHistoryDetailResponse(JobHistoryResponseModel):
    """One job snapshot and a bounded page of its ascending execution timeline."""

    job: JobRunResponse
    events: list[JobExecutionEventResponse]
    event_limit: int
    event_offset: int


__all__ = [
    "JobExecutionEventResponse",
    "JobHistoryDetailResponse",
    "JobHistoryListResponse",
    "JobRunResponse",
]
