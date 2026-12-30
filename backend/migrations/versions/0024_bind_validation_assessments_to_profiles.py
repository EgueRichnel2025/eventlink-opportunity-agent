"""Bind each new evidence assessment to the exact approved rule profile revision.

Revision ID: 0024_bind_validation_assessments_to_profiles
Revises: 0023_opportunity_validation_profiles
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0024_bind_validation_assessments_to_profiles"
down_revision: str | None = "0023_opportunity_validation_profiles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add nullable, legacy-compatible profile binding columns to assessment history."""
    op.add_column(
        "opportunity_validation_assessments",
        sa.Column("validation_profile_id", sa.Uuid(), nullable=True),
    )
    op.add_column(
        "opportunity_validation_assessments",
        sa.Column("validation_profile_revision", sa.Integer(), nullable=True),
    )
    op.add_column(
        "opportunity_validation_assessments",
        sa.Column("validation_profile_context_key", sa.Text(), nullable=True),
    )
    op.create_foreign_key(
        "fk_opp_validation_assessments_profile_revision",
        "opportunity_validation_assessments",
        "opportunity_validation_profile_revisions",
        ["validation_profile_id", "validation_profile_revision"],
        ["profile_id", "revision"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_opp_validation_assessments_profile_binding",
        "opportunity_validation_assessments",
        "((validation_profile_id IS NULL AND validation_profile_revision IS NULL "
        "AND validation_profile_context_key IS NULL) OR "
        "(validation_profile_id IS NOT NULL AND validation_profile_revision IS NOT NULL "
        "AND validation_profile_revision >= 1 "
        "AND validation_profile_context_key IS NOT NULL "
        "AND length(btrim(validation_profile_context_key)) > 0))",
    )


def downgrade() -> None:
    """Remove the profile binding without deleting historical assessment snapshots."""
    op.drop_constraint(
        "ck_opp_validation_assessments_profile_binding",
        "opportunity_validation_assessments",
        type_="check",
    )
    op.drop_constraint(
        "fk_opp_validation_assessments_profile_revision",
        "opportunity_validation_assessments",
        type_="foreignkey",
    )
    op.drop_column("opportunity_validation_assessments", "validation_profile_context_key")
    op.drop_column("opportunity_validation_assessments", "validation_profile_revision")
    op.drop_column("opportunity_validation_assessments", "validation_profile_id")
