"""Enforce immutability of persisted Job History execution events.

Revision ID: 0029_job_history_append_only_events
Revises: 0028_job_event_context
Create Date: 2026-12-30
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0029_job_history_append_only_events"
down_revision: str | None = "0028_job_event_context"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Reject updates and deletes at the database boundary for immutable events."""
    op.execute(
        """
        CREATE FUNCTION prevent_job_execution_event_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION 'job execution events are append-only'
                USING ERRCODE = '55000';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_job_execution_events_append_only
        BEFORE UPDATE OR DELETE ON job_execution_events
        FOR EACH ROW
        EXECUTE FUNCTION prevent_job_execution_event_mutation()
        """
    )


def downgrade() -> None:
    """Remove the append-only trigger and its dedicated trigger function."""
    op.execute(
        "DROP TRIGGER IF EXISTS trg_job_execution_events_append_only ON job_execution_events"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_job_execution_event_mutation()")
