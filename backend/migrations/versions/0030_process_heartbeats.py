"""Track liveness of independently deployed worker and scheduler processes.

Revision ID: 0030_process_heartbeats
Revises: 0029_job_history_append_only_events
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0030_process_heartbeats"
down_revision: str | None = "0029_job_history_append_only_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create a small operational heartbeat table with bounded process roles."""
    op.create_table(
        "process_heartbeats",
        sa.Column("process_id", sa.Uuid(), nullable=False),
        sa.Column("service_name", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("pid", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "role IN ('worker', 'scheduler')",
            name="ck_process_heartbeats_role",
        ),
        sa.CheckConstraint("pid > 0", name="ck_process_heartbeats_pid_positive"),
        sa.CheckConstraint(
            "stopped_at IS NULL OR stopped_at >= started_at",
            name="ck_process_heartbeats_stopped_after_started",
        ),
        sa.PrimaryKeyConstraint("process_id", name="pk_process_heartbeats"),
    )
    op.create_index(
        "ix_process_heartbeats_role_last_seen",
        "process_heartbeats",
        ["role", "last_heartbeat_at"],
    )
    op.create_index(
        "ix_process_heartbeats_stopped_at",
        "process_heartbeats",
        ["stopped_at"],
    )


def downgrade() -> None:
    """Drop only the operational process heartbeat table."""
    op.drop_index("ix_process_heartbeats_stopped_at", table_name="process_heartbeats")
    op.drop_index("ix_process_heartbeats_role_last_seen", table_name="process_heartbeats")
    op.drop_table("process_heartbeats")
