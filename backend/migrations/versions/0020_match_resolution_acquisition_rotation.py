"""Persist scheduler rotation timestamps for waiting identity cases.

Revision ID: 0020_match_resolution_acquisition_rotation
Revises: 0019_match_resolution_acquisition_attempts
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020_match_resolution_acquisition_rotation"
down_revision: str | None = "0019_match_resolution_acquisition_attempts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Track the last acquisition scan independently from domain update history."""
    op.add_column(
        "opportunity_match_resolution_cases",
        sa.Column("acquisition_checked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_index(
        "ix_match_resolution_cases_waiting_updated",
        table_name="opportunity_match_resolution_cases",
    )
    op.create_index(
        "ix_match_resolution_cases_waiting_acquisition_checked",
        "opportunity_match_resolution_cases",
        ["acquisition_checked_at", "updated_at"],
        unique=False,
        postgresql_where=sa.text("status = 'waiting_for_evidence'"),
    )


def downgrade() -> None:
    """Restore the original waiting-case index and remove scheduler metadata."""
    op.drop_index(
        "ix_match_resolution_cases_waiting_acquisition_checked",
        table_name="opportunity_match_resolution_cases",
    )
    op.create_index(
        "ix_match_resolution_cases_waiting_updated",
        "opportunity_match_resolution_cases",
        ["status", "updated_at"],
        unique=False,
        postgresql_where=sa.text("status = 'waiting_for_evidence'"),
    )
    op.drop_column("opportunity_match_resolution_cases", "acquisition_checked_at")
