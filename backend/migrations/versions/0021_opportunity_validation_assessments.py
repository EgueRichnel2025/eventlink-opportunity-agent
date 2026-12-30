"""Persist immutable canonical opportunity evidence assessments.

Revision ID: 0021_opportunity_validation_assessments
Revises: 0020_match_resolution_acquisition_rotation
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0021_opportunity_validation_assessments"
down_revision: str | None = "0020_match_resolution_acquisition_rotation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create append-only assessments bound to exact canonical opportunity versions."""
    op.create_table(
        "opportunity_validation_assessments",
        sa.Column("assessment_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("opportunity_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("rule_set_category", sa.Text(), nullable=False),
        sa.Column("rule_set_version", sa.Text(), nullable=False),
        sa.Column("policy_version", sa.Text(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fields_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("reasons_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.CheckConstraint(
            "opportunity_version >= 1",
            name="ck_opportunity_validation_assessments_positive_version",
        ),
        sa.CheckConstraint(
            "status IN ('UNVERIFIED', 'PARTIALLY_VERIFIED', 'VERIFIED', "
            "'CONFLICTING', 'REVIEW_REQUIRED', 'INVALID')",
            name="ck_opportunity_validation_assessments_status",
        ),
        sa.CheckConstraint(
            "length(btrim(rule_set_category)) > 0",
            name="ck_opportunity_validation_assessments_rule_set_category",
        ),
        sa.CheckConstraint(
            "length(btrim(rule_set_version)) > 0",
            name="ck_opportunity_validation_assessments_rule_set_version",
        ),
        sa.CheckConstraint(
            "length(btrim(policy_version)) > 0",
            name="ck_opportunity_validation_assessments_policy_version",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(fields_json) = 'array'",
            name="ck_opportunity_validation_assessments_fields_array",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(reasons_json) = 'array'",
            name="ck_opportunity_validation_assessments_reasons_array",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_opportunity_validation_assessments_opportunity_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("assessment_id"),
    )
    op.create_index(
        "ix_opportunity_validation_assessments_opportunity_history",
        "opportunity_validation_assessments",
        ["opportunity_id", "opportunity_version", "evaluated_at", "assessment_id"],
        unique=False,
    )
    op.create_index(
        "ix_opportunity_validation_assessments_status_evaluated",
        "opportunity_validation_assessments",
        ["status", "evaluated_at"],
        unique=False,
    )


def downgrade() -> None:
    """Remove assessment history without changing canonical opportunity data."""
    op.drop_index(
        "ix_opportunity_validation_assessments_status_evaluated",
        table_name="opportunity_validation_assessments",
    )
    op.drop_index(
        "ix_opportunity_validation_assessments_opportunity_history",
        table_name="opportunity_validation_assessments",
    )
    op.drop_table("opportunity_validation_assessments")
