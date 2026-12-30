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
    trigger: str | None = None
    source_id: EntityId | None = None
    parent_job_id: EntityId | None = None
    correlation_id: str | None = None
    trace_id: str | None = None
    duration_ms: int | None = None
    error_code: str | None = None
    error_category: str | None = None
    details: dict[str, JSONValue] = field(default_factory=dict)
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
        if self.duration_ms is not None and (
            type(self.duration_ms) is not int or self.duration_ms < 0
        ):
            raise ValueError("Job event duration_ms must be a non-negative integer.")
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("Unsupported job event schema version.")
        if not isinstance(self.details, dict):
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
                not isinstance(key, str)
                or not key
                or len(key) > 64
                or any(fragment in key.casefold() for fragment in sensitive_fragments)
            ):
                raise ValueError("Job event details contain a sensitive or invalid field name.")
            if type(value) not in (str, int, float, bool, type(None)):
                raise ValueError("Job event details values must be scalar JSON values.")
            if isinstance(value, str) and len(value) > 160:
                raise ValueError("Job event detail strings must not exceed 160 characters.")
        # Copy the caller's mapping so an emitted event cannot be changed afterwards.
        object.__setattr__(self, "details", dict(self.details))


__all__ = ["JobEventType", "JobExecutionEvent", "JobStatus", "JSONScalar", "JSONValue"]
