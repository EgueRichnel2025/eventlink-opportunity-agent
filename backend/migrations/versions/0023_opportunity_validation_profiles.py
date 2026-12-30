"""Add the owner-governed, versioned opportunity-validation profile registry.

Revision ID: 0023_opportunity_validation_profiles
Revises: 0022_source_field_authority_grants
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0023_opportunity_validation_profiles"
down_revision: str | None = "0022_source_field_authority_grants"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_STATUSES = "'DRAFT', 'IN_REVIEW', 'APPROVED', 'RETIRED'"


def upgrade() -> None:
    """Create an empty registry; no default or approved profile is seeded."""
    op.create_table(
        "opportunity_validation_profiles",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("profile_version", sa.Text(), nullable=False),
        sa.Column("context_key", sa.Text(), nullable=False),
        sa.Column("current_revision", sa.Integer(), nullable=False),
        sa.Column("current_status", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "current_revision >= 1",
            name="ck_opportunity_validation_profiles_positive_current_revision",
        ),
        sa.CheckConstraint(
            f"current_status IN ({_STATUSES})",
            name="ck_opportunity_validation_profiles_current_status",
        ),
        sa.CheckConstraint(
            "category = lower(btrim(category)) AND category ~ '^[a-z][a-z0-9_]*$' "
            "AND length(btrim(profile_version)) > 0 "
            "AND context_key = lower(btrim(context_key)) "
            "AND context_key ~ '^[a-z][a-z0-9_-]*$'",
            name="ck_opportunity_validation_profiles_identity_fields",
        ),
        sa.PrimaryKeyConstraint("profile_id", name="pk_opportunity_validation_profiles"),
        sa.UniqueConstraint(
            "category",
            "context_key",
            "profile_version",
            name="uq_opportunity_validation_profiles_category_context_version",
        ),
    )
    op.create_table(
        "opportunity_validation_profile_revisions",
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column(
            "required_fields",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "critical_fields",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_by", sa.Text(), nullable=False),
        sa.Column("change_reason", sa.Text(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "revision >= 1",
            name="ck_opportunity_validation_profile_revisions_positive_revision",
        ),
        sa.CheckConstraint(
            f"status IN ({_STATUSES})",
            name="ck_opportunity_validation_profile_revisions_status",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(required_fields) = 'array' AND required_fields <> '[]'::jsonb",
            name="ck_opp_val_profile_revs_required_array",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(critical_fields) = 'array' AND critical_fields <@ required_fields",
            name="ck_opp_val_profile_revs_critical_array",
        ),
        sa.CheckConstraint(
            "((status IN ('APPROVED', 'RETIRED')) AND reviewed_at IS NOT NULL) OR "
            "((status IN ('DRAFT', 'IN_REVIEW')) AND reviewed_at IS NULL)",
            name="ck_opp_val_profile_revs_review_evidence",
        ),
        sa.CheckConstraint(
            "length(btrim(decided_by)) > 0 AND length(btrim(change_reason)) > 0",
            name="ck_opp_val_profile_revs_audit_evidence",
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["opportunity_validation_profiles.profile_id"],
            name="fk_opportunity_validation_profile_revisions_profile",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "profile_id",
            "revision",
            name="pk_opportunity_validation_profile_revisions",
        ),
        sa.UniqueConstraint(
            "profile_id",
            "revision",
            "status",
            name="uq_opportunity_validation_profile_revisions_revision_status",
        ),
    )
    op.create_foreign_key(
        "fk_opportunity_validation_profiles_current_revision",
        "opportunity_validation_profiles",
        "opportunity_validation_profile_revisions",
        ["profile_id", "current_revision", "current_status"],
        ["profile_id", "revision", "status"],
        ondelete="RESTRICT",
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_index(
        "ix_opportunity_validation_profiles_category_context_status",
        "opportunity_validation_profiles",
        ["category", "context_key", "current_status"],
        unique=False,
    )
    op.create_index(
        "uq_opportunity_validation_profiles_approved_category_context",
        "opportunity_validation_profiles",
        ["category", "context_key"],
        unique=True,
        postgresql_where=sa.text("current_status = 'APPROVED'"),
    )
    op.create_index(
        "ix_opp_val_profile_revs_history",
        "opportunity_validation_profile_revisions",
        ["profile_id", "revision"],
        unique=False,
    )


def downgrade() -> None:
    """Remove the empty profile registry without touching validation assessments."""
    op.drop_index(
        "ix_opp_val_profile_revs_history",
        table_name="opportunity_validation_profile_revisions",
    )
    op.drop_index(
        "uq_opportunity_validation_profiles_approved_category_context",
        table_name="opportunity_validation_profiles",
    )
    op.drop_index(
        "ix_opportunity_validation_profiles_category_context_status",
        table_name="opportunity_validation_profiles",
    )
    op.drop_constraint(
        "fk_opportunity_validation_profiles_current_revision",
        "opportunity_validation_profiles",
        type_="foreignkey",
    )
    op.drop_table("opportunity_validation_profile_revisions")
    op.drop_table("opportunity_validation_profiles")
