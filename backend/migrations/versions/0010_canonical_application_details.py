"""Persist verified application details on immutable opportunity snapshots.

Revision ID: 0010_canonical_application_details
Revises: 0009_match_candidate_retrieval
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_canonical_application_details"
down_revision: str | None = "0009_match_candidate_retrieval"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "canonical_opportunity_versions",
        sa.Column("application_deadline", sa.Date(), nullable=True),
    )
    op.add_column(
        "canonical_opportunity_versions",
        sa.Column("application_url", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("canonical_opportunity_versions", "application_url")
    op.drop_column("canonical_opportunity_versions", "application_deadline")
