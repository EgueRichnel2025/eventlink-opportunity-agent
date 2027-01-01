"""Track active/closed status for Himalayas listings and immutable observations.

Revision ID: 0034_himalayas_listing_status_tracking
Revises: 0033_jobicy_listing_status_tracking
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0034_himalayas_listing_status_tracking"
down_revision: str | None = "0033_jobicy_listing_status_tracking"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create current-status and append-only status-history tables."""
    for table_name, history in (
        ("himalayas_listing_statuses", False),
        ("himalayas_listing_status_history", True),
    ):
        columns = [
            sa.Column("source_id", sa.Uuid(), nullable=False),
            sa.Column("external_job_id", sa.Text(), nullable=False),
            sa.Column("status", sa.Text(), nullable=False),
            sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        ]
        if history:
            columns.insert(0, sa.Column("observation_id", sa.Uuid(), nullable=False))
        columns.extend(
            [
                sa.CheckConstraint(
                    "status IN ('active', 'closed')",
                    name=f"ck_{table_name}_status",
                ),
                sa.CheckConstraint(
                    "external_job_id ~ '^[a-z0-9][a-z0-9-]{0,119}/[a-z0-9][a-z0-9-]{0,179}$'",
                    name=f"ck_{table_name}_external_id",
                ),
                sa.ForeignKeyConstraint(
                    ["source_id"],
                    ["source_authorizations.source_id"],
                    name=f"fk_{table_name}_source",
                    ondelete="RESTRICT",
                ),
                sa.PrimaryKeyConstraint(
                    *(["observation_id"] if history else ["source_id", "external_job_id"]),
                    name=f"pk_{table_name}",
                ),
            ]
        )
        op.create_table(table_name, *columns)
    op.create_index(
        "ix_himalayas_listing_statuses_status_checked",
        "himalayas_listing_statuses",
        ["status", "checked_at"],
    )
    op.create_index(
        "ix_himalayas_listing_status_history_source_job_checked",
        "himalayas_listing_status_history",
        ["source_id", "external_job_id", "checked_at"],
    )
    op.execute(
        """
        CREATE FUNCTION public.prevent_himalayas_listing_status_history_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Himalayas listing status history is append-only'
                USING ERRCODE = '55000';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_himalayas_listing_status_history_append_only
        BEFORE UPDATE OR DELETE ON public.himalayas_listing_status_history
        FOR EACH ROW EXECUTE FUNCTION public.prevent_himalayas_listing_status_history_mutation()
        """
    )


def downgrade() -> None:
    """Remove Himalayas status tracking without modifying source publications."""
    op.execute(
        "DROP TRIGGER IF EXISTS trg_himalayas_listing_status_history_append_only "
        "ON public.himalayas_listing_status_history"
    )
    op.execute("DROP FUNCTION IF EXISTS public.prevent_himalayas_listing_status_history_mutation()")
    op.drop_index(
        "ix_himalayas_listing_status_history_source_job_checked",
        table_name="himalayas_listing_status_history",
    )
    op.drop_table("himalayas_listing_status_history")
    op.drop_index(
        "ix_himalayas_listing_statuses_status_checked",
        table_name="himalayas_listing_statuses",
    )
    op.drop_table("himalayas_listing_statuses")
