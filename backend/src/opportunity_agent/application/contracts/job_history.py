"""Versioned application contract for durable operational job history."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from opportunity_agent.domain.shared.identifiers import EntityId

type JSONScalar = str | int | float | bool | None
type JSONValue = JSONScalar | list["JSONValue"] | dict[str, "JSONValue"]


class JobStatus(StrEnum):
    """Current operational status recorded by Job History, not business status."""

    QUEUED = "queued"
    RUNNING = "running"
    WAITING = "waiting"
    SUCCEEDED = "succeeded"
    PARTIALLY_SUCCEEDED = "partially_succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    UNKNOWN = "unknown"


class JobEventType(StrEnum):
    """Stable lifecycle events appended to one job's operational history."""

    ACCEPTED = "accepted"
    QUEUED = "queued"
    STARTED = "started"
    PROGRESS = "progress"
    WARNING = "warning"
    RETRY_SCHEDULED = "retry_scheduled"
    SUCCEEDED = "succeeded"
    PARTIALLY_SUCCEEDED = "partially_succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


@dataclass(frozen=True, slots=True)
class JobRunRecord:
    """Current operational summary derived from the latest persisted job event."""

    job_id: EntityId
    job_type: str
    trigger_type: str
    status: JobStatus
    component: str
    operation: str
    source_id: EntityId | None
    parent_job_id: EntityId | None
    correlation_id: str | None
    trace_id: str | None
    attempt_count: int
    last_event_sequence: int
    last_error_code: str | None
    last_error_category: str | None
    result_summary: dict[str, JSONScalar] | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    updated_at: datetime

    def __post_init__(self) -> None:
        if self.attempt_count < 0 or self.last_event_sequence < 1:
            raise ValueError("Job run counters must be non-negative and include an event.")
        for name, value in (("created_at", self.created_at), ("updated_at", self.updated_at)):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"Job run {name} must be timezone-aware.")
        if self.started_at is not None and (
            self.started_at.tzinfo is None or self.started_at.utcoffset() is None
        ):
            raise ValueError("Job run started_at must be timezone-aware.")
        if self.finished_at is not None and (
            self.finished_at.tzinfo is None or self.finished_at.utcoffset() is None
        ):
            raise ValueError("Job run finished_at must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class JobExecutionEvent:
    """One sanitized, immutable observation of a job lifecycle transition."""

    event_id: EntityId
    job_id: EntityId
    job_type: str
    event_type: JobEventType
    occurred_at: datetime
    component: str
    operation: str
    status: JobStatus
    sequence: int | None = None
    trigger: str | None = None
    source_id: EntityId | None = None
    parent_job_id: EntityId | None = None
    correlation_id: str | None = None
    trace_id: str | None = None
    duration_ms: int | None = None
    error_code: str | None = None
    error_category: str | None = None
    details: dict[str, JSONValue] = field(default_factory=lambda: dict[str, JSONValue]())
    schema_version: int = 1

    def __post_init__(self) -> None:
        if self.occurred_at.tzinfo is None or self.occurred_at.utcoffset() is None:
            raise ValueError("Job event occurred_at must be timezone-aware.")
        for name, value in (
            ("job_type", self.job_type),
            ("component", self.component),
            ("operation", self.operation),
        ):
            if not value.strip() or len(value) > 120:
                raise ValueError(f"Job event {name} must be non-empty and at most 120 characters.")
        for name, value in (
            ("trigger", self.trigger),
            ("correlation_id", self.correlation_id),
            ("trace_id", self.trace_id),
            ("error_code", self.error_code),
            ("error_category", self.error_category),
        ):
            if value is not None and (not value.strip() or len(value) > 160):
                raise ValueError(f"Job event {name} must be non-empty and at most 160 characters.")
        if self.sequence is not None and (type(self.sequence) is not int or self.sequence < 1):
            raise ValueError("Job event sequence must be a positive integer when persisted.")
        if self.duration_ms is not None and (
            type(self.duration_ms) is not int or self.duration_ms < 0
        ):
            raise ValueError("Job event duration_ms must be a non-negative integer.")
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("Unsupported job event schema version.")
        if type(self.details) is not dict:
            raise ValueError("Job event details must be a JSON object.")
        if len(self.details) > 32:
            raise ValueError("Job event details cannot contain more than 32 top-level fields.")
        sensitive_fragments = (
            "token",
            "password",
            "secret",
            "authorization",
            "email",
            "prompt",
            "content",
            "body",
            "url",
            "query",
            "profile",
            "cookie",
        )
        for key, value in self.details.items():
            if (
                type(key) is not str
                or not key
                or len(key) > 64
                or any(fragment in key.casefold() for fragment in sensitive_fragments)
            ):
                raise ValueError("Job event details contain a sensitive or invalid field name.")
            if type(value) not in (str, int, float, bool, type(None)):
                raise ValueError("Job event details values must be scalar JSON values.")
            if type(value) is str and len(value) > 160:
                raise ValueError("Job event detail strings must not exceed 160 characters.")
        # Copy the caller's mapping so an emitted event cannot be changed afterwards.
        object.__setattr__(self, "details", dict(self.details))


__all__ = [
    "JobEventType",
    "JobExecutionEvent",
    "JobRunRecord",
    "JobStatus",
    "JSONScalar",
    "JSONValue",
]
