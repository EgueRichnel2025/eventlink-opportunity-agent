"""Create durable job summaries and append-only execution events.

Revision ID: 0027_job_execution_history
Revises: 0026_source_item_deduplication_decisions
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0027_job_execution_history"
down_revision: str | None = "0026_source_item_deduplication_decisions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create empty operational history tables without touching business data."""
    op.create_table(
        "job_runs",
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("job_type", sa.Text(), nullable=False),
        sa.Column("trigger_type", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("component", sa.Text(), nullable=False),
        sa.Column("operation", sa.Text(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=True),
        sa.Column("parent_job_id", sa.Uuid(), nullable=True),
        sa.Column("correlation_id", sa.Text(), nullable=True),
        sa.Column("trace_id", sa.Text(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("last_event_sequence", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("last_error_code", sa.Text(), nullable=True),
        sa.Column("last_error_category", sa.Text(), nullable=True),
        sa.Column("result_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'waiting', 'succeeded', "
            "'partially_succeeded', 'failed', 'cancelled', 'expired', 'unknown')",
            name="ck_job_runs_status",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_job_runs_attempt_count_nonnegative"),
        sa.CheckConstraint(
            "last_event_sequence >= 0",
            name="ck_job_runs_last_event_sequence_nonnegative",
        ),
        sa.CheckConstraint(
            "(finished_at IS NULL) OR (started_at IS NOT NULL AND finished_at >= started_at)",
            name="ck_job_runs_finished_after_started",
        ),
        sa.CheckConstraint(
            "result_summary IS NULL OR jsonb_typeof(result_summary) = 'object'",
            name="ck_job_runs_result_summary_object",
        ),
        sa.ForeignKeyConstraint(
            ["parent_job_id"],
            ["job_runs.job_id"],
            name="fk_job_runs_parent_job",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("job_id", name="pk_job_runs"),
    )
    op.create_index("ix_job_runs_status_updated_at", "job_runs", ["status", "updated_at"])
    op.create_index("ix_job_runs_type_created_at", "job_runs", ["job_type", "created_at"])
    op.create_index("ix_job_runs_correlation_id", "job_runs", ["correlation_id"])

    op.create_table(
        "job_execution_events",
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("component", sa.Text(), nullable=False),
        sa.Column("operation", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("error_category", sa.Text(), nullable=True),
        sa.Column(
            "details_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("schema_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.CheckConstraint("sequence >= 1", name="ck_job_execution_events_sequence_positive"),
        sa.CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0",
            name="ck_job_execution_events_duration",
        ),
        sa.CheckConstraint("schema_version = 1", name="ck_job_execution_events_schema_version"),
        sa.CheckConstraint(
            "jsonb_typeof(details_json) = 'object'",
            name="ck_job_execution_events_details_object",
        ),
        sa.ForeignKeyConstraint(
            ["job_id"], ["job_runs.job_id"], name="fk_job_execution_events_job", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("event_id", name="pk_job_execution_events"),
        sa.UniqueConstraint("job_id", "sequence", name="uq_job_execution_events_job_sequence"),
    )
    op.create_index(
        "ix_job_execution_events_job_sequence", "job_execution_events", ["job_id", "sequence"]
    )
    op.create_index("ix_job_execution_events_occurred_at", "job_execution_events", ["occurred_at"])
    op.create_index(
        "ix_job_execution_events_type_occurred_at",
        "job_execution_events",
        ["event_type", "occurred_at"],
    )


def downgrade() -> None:
    """Drop only the two new operational history tables."""
    op.drop_index("ix_job_execution_events_type_occurred_at", table_name="job_execution_events")
    op.drop_index("ix_job_execution_events_occurred_at", table_name="job_execution_events")
    op.drop_index("ix_job_execution_events_job_sequence", table_name="job_execution_events")
    op.drop_table("job_execution_events")
    op.drop_index("ix_job_runs_correlation_id", table_name="job_runs")
    op.drop_index("ix_job_runs_type_created_at", table_name="job_runs")
    op.drop_index("ix_job_runs_status_updated_at", table_name="job_runs")
    op.drop_table("job_runs")
