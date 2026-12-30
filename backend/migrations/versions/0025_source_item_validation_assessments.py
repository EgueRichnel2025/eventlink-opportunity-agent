"""Add immutable pre-canonical Source Item validation assessments.

Revision ID: 0025_source_item_validation_assessments
Revises: 0024_bind_validation_assessments_to_profiles
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0025_source_item_validation_assessments"
down_revision: str | None = "0024_bind_validation_assessments_to_profiles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_STATUSES = (
    "'ACCEPTED_FOR_DEDUPLICATION', 'NEEDS_REVIEW', 'INSUFFICIENT_EVIDENCE', 'NO_APPROVED_PROFILE'"
)


def upgrade() -> None:
    """Create an empty append-only assessment history independent of canonical opportunities."""
    op.create_table(
        "source_item_validation_assessments",
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column("evaluation_key", sa.Text(), nullable=False),
        sa.Column("source_item_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("candidate_category", sa.Text(), nullable=False),
        sa.Column("context_key", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("policy_version", sa.Text(), nullable=False),
        sa.Column("analyzer_version", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.Column("schema_version", sa.Text(), nullable=False),
        sa.Column("source_authorization_version", sa.Integer(), nullable=True),
        sa.Column("validation_profile_id", sa.Uuid(), nullable=True),
        sa.Column("validation_profile_revision", sa.Integer(), nullable=True),
        sa.Column("validation_profile_version", sa.Text(), nullable=True),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "fields_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "reasons_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_item_version >= 1",
            name="ck_source_item_validation_positive_version",
        ),
        sa.CheckConstraint(
            "candidate_category = lower(btrim(candidate_category)) "
            "AND candidate_category ~ '^[a-z][a-z0-9_]*$' "
            "AND context_key = lower(btrim(context_key)) "
            "AND context_key ~ '^[a-z][a-z0-9_-]*$'",
            name="ck_source_item_validation_category_context",
        ),
        sa.CheckConstraint(
            f"status IN ({_STATUSES})",
            name="ck_source_item_validation_status",
        ),
        sa.CheckConstraint(
            "((status = 'NO_APPROVED_PROFILE' AND validation_profile_id IS NULL "
            "AND validation_profile_revision IS NULL AND validation_profile_version IS NULL) "
            "OR (status <> 'NO_APPROVED_PROFILE' AND validation_profile_id IS NOT NULL "
            "AND validation_profile_revision IS NOT NULL "
            "AND validation_profile_revision >= 1 AND validation_profile_version IS NOT NULL "
            "AND length(btrim(validation_profile_version)) > 0))",
            name="ck_source_item_validation_profile_binding",
        ),
        sa.CheckConstraint(
            "source_authorization_version IS NULL OR source_authorization_version >= 1",
            name="ck_source_item_validation_authorization_version",
        ),
        sa.CheckConstraint(
            "evaluation_key ~ '^[a-f0-9]{64}$'",
            name="ck_source_item_validation_evaluation_key",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(fields_json) = 'array'",
            name="ck_source_item_validation_fields_array",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(reasons_json) = 'array'",
            name="ck_source_item_validation_reasons_array",
        ),
        sa.CheckConstraint(
            "(status = 'NO_APPROVED_PROFILE' AND jsonb_array_length(fields_json) = 0 "
            "AND reasons_json ? 'no_approved_profile') OR "
            "(status <> 'NO_APPROVED_PROFILE' AND jsonb_array_length(fields_json) > 0)",
            name="ck_source_item_validation_no_profile_shape",
        ),
        sa.CheckConstraint(
            "status <> 'ACCEPTED_FOR_DEDUPLICATION' OR reasons_json = '[]'::jsonb",
            name="ck_source_item_validation_accepted_reasons_empty",
        ),
        sa.CheckConstraint(
            "status = 'ACCEPTED_FOR_DEDUPLICATION' OR jsonb_array_length(reasons_json) > 0",
            name="ck_source_item_validation_nonaccepted_reason_present",
        ),
        sa.CheckConstraint(
            "length(btrim(policy_version)) > 0 "
            "AND length(btrim(analyzer_version)) > 0 "
            "AND length(btrim(prompt_version)) > 0 "
            "AND length(btrim(schema_version)) > 0",
            name="ck_source_item_validation_versions_nonblank",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_item_validation_source_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id", "source_authorization_version"],
            ["source_authorization_versions.source_id", "source_authorization_versions.version"],
            name="fk_source_item_validation_source_authorization_revision",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["validation_profile_id", "validation_profile_revision"],
            [
                "opportunity_validation_profile_revisions.profile_id",
                "opportunity_validation_profile_revisions.revision",
            ],
            name="fk_source_item_validation_profile_revision",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("assessment_id", name="pk_source_item_validation_assessments"),
        sa.UniqueConstraint(
            "evaluation_key",
            name="uq_source_item_validation_evaluation_key",
        ),
    )
    op.create_index(
        "ix_source_item_validation_source_history",
        "source_item_validation_assessments",
        ["source_item_id", "source_item_version", "evaluated_at"],
        unique=False,
    )
    op.create_index(
        "ix_source_item_validation_profile",
        "source_item_validation_assessments",
        ["validation_profile_id", "validation_profile_revision"],
        unique=False,
    )
    op.create_index(
        "ix_source_item_validation_status",
        "source_item_validation_assessments",
        ["status", "evaluated_at"],
        unique=False,
    )


def downgrade() -> None:
    """Drop only the Source Item assessment history table and its indexes."""
    op.drop_index(
        "ix_source_item_validation_status",
        table_name="source_item_validation_assessments",
    )
    op.drop_index(
        "ix_source_item_validation_profile",
        table_name="source_item_validation_assessments",
    )
    op.drop_index(
        "ix_source_item_validation_source_history",
        table_name="source_item_validation_assessments",
    )
    op.drop_table("source_item_validation_assessments")
