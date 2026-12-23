"""Persist structured classification in canonical opportunity snapshots.

Revision ID: 0008_canonical_classification
Revises: 0007_assertion_evidence
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_canonical_classification"
down_revision: str | None = "0007_assertion_evidence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "canonical_opportunity_versions",
        sa.Column(
            "classification",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("canonical_opportunity_versions", "classification")
