"""Track Jobicy listing status and immutable status observations.

Revision ID: 0033_jobicy_listing_status_tracking
Revises: 0032_opaque_source_discovery_cursor_tokens
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0033_jobicy_listing_status_tracking"
down_revision: str | None = "0032_opaque_source_discovery_cursor_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create latest-status projection and append-only status-history table."""
    op.create_table(
        "jobicy_listing_statuses",
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("external_job_id", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'closed', 'unknown')",
            name="ck_jobicy_listing_statuses_status",
        ),
        sa.CheckConstraint(
            "external_job_id ~ '^[1-9][0-9]{0,15}$'",
            name="ck_jobicy_listing_statuses_external_id",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["source_authorizations.source_id"],
            name="fk_jobicy_listing_statuses_source",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "source_id", "external_job_id", name="pk_jobicy_listing_statuses"
        ),
    )
    op.create_index(
        "ix_jobicy_listing_statuses_status_checked",
        "jobicy_listing_statuses",
        ["status", "checked_at"],
    )
    op.create_table(
        "jobicy_listing_status_history",
        sa.Column("observation_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("external_job_id", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'closed', 'unknown')",
            name="ck_jobicy_listing_status_history_status",
        ),
        sa.CheckConstraint(
            "external_job_id ~ '^[1-9][0-9]{0,15}$'",
            name="ck_jobicy_listing_status_history_external_id",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["source_authorizations.source_id"],
            name="fk_jobicy_listing_status_history_source",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("observation_id", name="pk_jobicy_listing_status_history"),
    )
    op.create_index(
        "ix_jobicy_listing_status_history_source_job_checked",
        "jobicy_listing_status_history",
        ["source_id", "external_job_id", "checked_at"],
    )
    op.execute(
        """
        CREATE FUNCTION public.prevent_jobicy_listing_status_history_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Jobicy listing status history is append-only'
                USING ERRCODE = '55000';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_jobicy_listing_status_history_append_only
        BEFORE UPDATE OR DELETE ON public.jobicy_listing_status_history
        FOR EACH ROW EXECUTE FUNCTION public.prevent_jobicy_listing_status_history_mutation()
        """
    )


def downgrade() -> None:
    """Remove status tracking while preserving all other source publications."""
    op.execute(
        "DROP TRIGGER IF EXISTS trg_jobicy_listing_status_history_append_only "
        "ON public.jobicy_listing_status_history"
    )
    op.execute("DROP FUNCTION IF EXISTS public.prevent_jobicy_listing_status_history_mutation()")
    op.drop_index(
        "ix_jobicy_listing_status_history_source_job_checked",
        table_name="jobicy_listing_status_history",
    )
    op.drop_table("jobicy_listing_status_history")
    op.drop_index(
        "ix_jobicy_listing_statuses_status_checked",
        table_name="jobicy_listing_statuses",
    )
    op.drop_table("jobicy_listing_statuses")
