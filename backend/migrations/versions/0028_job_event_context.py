"""Persist correlation and provenance references on each job execution event.

Revision ID: 0028_job_event_context
Revises: 0027_job_execution_history
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028_job_event_context"
down_revision: str | None = "0027_job_execution_history"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add only opaque causal and source references to immutable execution events."""
    op.add_column("job_execution_events", sa.Column("job_type", sa.Text(), nullable=True))
    op.execute(
        "UPDATE job_execution_events AS events "
        "SET job_type = runs.job_type FROM job_runs AS runs "
        "WHERE events.job_id = runs.job_id"
    )
    op.alter_column("job_execution_events", "job_type", nullable=False)
    op.add_column("job_execution_events", sa.Column("trigger", sa.Text(), nullable=True))
    op.add_column("job_execution_events", sa.Column("source_id", sa.Uuid(), nullable=True))
    op.add_column("job_execution_events", sa.Column("parent_job_id", sa.Uuid(), nullable=True))
    op.add_column("job_execution_events", sa.Column("correlation_id", sa.Text(), nullable=True))
    op.add_column("job_execution_events", sa.Column("trace_id", sa.Text(), nullable=True))
    op.create_index(
        "ix_job_execution_events_correlation_id",
        "job_execution_events",
        ["correlation_id"],
    )


def downgrade() -> None:
    """Remove only the event context columns and their supporting index."""
    op.drop_index("ix_job_execution_events_correlation_id", table_name="job_execution_events")
    op.drop_column("job_execution_events", "trace_id")
    op.drop_column("job_execution_events", "correlation_id")
    op.drop_column("job_execution_events", "parent_job_id")
    op.drop_column("job_execution_events", "source_id")
    op.drop_column("job_execution_events", "trigger")
    op.drop_column("job_execution_events", "job_type")
