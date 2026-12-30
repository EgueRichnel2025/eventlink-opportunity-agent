"""PostgreSQL mappings for current job summaries and append-only execution events."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class JobRunModel(Base):
    """Latest operational projection for one logical job, not a business entity."""

    __tablename__ = "job_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'waiting', 'succeeded', "
            "'partially_succeeded', 'failed', 'cancelled', 'expired', 'unknown')",
            name="ck_job_runs_status",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_job_runs_attempt_count_nonnegative"),
        CheckConstraint(
            "last_event_sequence >= 0",
            name="ck_job_runs_last_event_sequence_nonnegative",
        ),
        CheckConstraint(
            "(finished_at IS NULL) OR (started_at IS NOT NULL AND finished_at >= started_at)",
            name="ck_job_runs_finished_after_started",
        ),
        CheckConstraint(
            "result_summary IS NULL OR jsonb_typeof(result_summary) = 'object'",
            name="ck_job_runs_result_summary_object",
        ),
        ForeignKeyConstraint(
            ["parent_job_id"],
            ["job_runs.job_id"],
            name="fk_job_runs_parent_job",
            ondelete="SET NULL",
        ),
        Index("ix_job_runs_status_updated_at", "status", "updated_at"),
        Index("ix_job_runs_type_created_at", "job_type", "created_at"),
        Index("ix_job_runs_correlation_id", "correlation_id"),
    )

    job_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    job_type: Mapped[str] = mapped_column(Text, nullable=False)
    trigger_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    component: Mapped[str] = mapped_column(Text, nullable=False)
    operation: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    parent_job_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    trace_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    last_event_sequence: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    last_error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error_category: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_summary: Mapped[dict[str, object] | None] = mapped_column(
        JSONB(none_as_null=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class JobExecutionEventModel(Base):
    """Append-only, ordered lifecycle event for one durable job run."""

    __tablename__ = "job_execution_events"
    __table_args__ = (
        UniqueConstraint("job_id", "sequence", name="uq_job_execution_events_job_sequence"),
        CheckConstraint("sequence >= 1", name="ck_job_execution_events_sequence_positive"),
        CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0", name="ck_job_execution_events_duration"
        ),
        CheckConstraint("schema_version = 1", name="ck_job_execution_events_schema_version"),
        CheckConstraint(
            "jsonb_typeof(details_json) = 'object'",
            name="ck_job_execution_events_details_object",
        ),
        ForeignKeyConstraint(
            ["job_id"],
            ["job_runs.job_id"],
            name="fk_job_execution_events_job",
            ondelete="RESTRICT",
        ),
        Index("ix_job_execution_events_job_sequence", "job_id", "sequence"),
        Index("ix_job_execution_events_occurred_at", "occurred_at"),
        Index("ix_job_execution_events_type_occurred_at", "event_type", "occurred_at"),
        Index("ix_job_execution_events_correlation_id", "correlation_id"),
    )

    event_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    job_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    job_type: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    component: Mapped[str] = mapped_column(Text, nullable=False)
    operation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    trigger: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    parent_job_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    trace_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_code: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_category: Mapped[str | None] = mapped_column(Text, nullable=True)
    details_json: Mapped[dict[str, object]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))


__all__ = ["JobExecutionEventModel", "JobRunModel"]
