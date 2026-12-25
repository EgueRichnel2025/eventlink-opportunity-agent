"""Persist append-only evidence evaluations for exact match candidate versions.

Revision ID: 0014_match_evaluation_history
Revises: 0013_source_hosts_gin
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0014_match_evaluation_history"
down_revision: str | None = "0013_source_hosts_gin"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "opportunity_match_evaluations",
        sa.Column("evaluation_id", sa.Uuid(), nullable=False),
        sa.Column("evaluation_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("source_item_id", sa.Uuid(), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("opportunity_id", sa.Uuid(), nullable=False),
        sa.Column("opportunity_version", sa.Integer(), nullable=False),
        sa.Column("retrieval_methods", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("retrieval_version", sa.String(length=128), nullable=False),
        sa.Column("candidate_retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retrieval_score", sa.Numeric(precision=20, scale=18), nullable=True),
        sa.Column("evaluation_version", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("suggested_outcome", sa.String(length=32), nullable=True),
        sa.Column("basis", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("compared_source_item_count", sa.Integer(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "length(evaluation_fingerprint) = 64",
            name="ck_match_evaluations_fingerprint_length",
        ),
        sa.CheckConstraint(
            "source_item_version >= 1 AND opportunity_version >= 1",
            name="ck_match_evaluations_positive_versions",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(retrieval_methods) = 'array' "
            "AND jsonb_array_length(retrieval_methods) > 0",
            name="ck_match_evaluations_retrieval_methods",
        ),
        sa.CheckConstraint(
            "retrieval_score IS NULL OR (retrieval_score >= 0 AND retrieval_score <= 1)",
            name="ck_match_evaluations_retrieval_score",
        ),
        sa.CheckConstraint(
            "status IN ('decisive_same', 'decisive_distinct', 'internal_conflict', "
            "'uncertain', 'insufficient_evidence', 'stale_candidate')",
            name="ck_match_evaluations_status",
        ),
        sa.CheckConstraint(
            "suggested_outcome IS NULL OR suggested_outcome IN "
            "('same_opportunity', 'distinct_opportunity', 'uncertain_match')",
            name="ck_match_evaluations_suggested_outcome",
        ),
        sa.CheckConstraint(
            "(status = 'decisive_same' AND suggested_outcome = 'same_opportunity') OR "
            "(status = 'decisive_distinct' AND suggested_outcome = 'distinct_opportunity') OR "
            "(status IN ('internal_conflict', 'uncertain') "
            "AND suggested_outcome = 'uncertain_match') OR "
            "(status IN ('insufficient_evidence', 'stale_candidate') "
            "AND suggested_outcome IS NULL)",
            name="ck_match_evaluations_status_outcome",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(basis) = 'array' AND "
            "((suggested_outcome IS NULL AND jsonb_array_length(basis) = 0) OR "
            "(suggested_outcome IS NOT NULL AND jsonb_array_length(basis) > 0))",
            name="ck_match_evaluations_basis_consistency",
        ),
        sa.CheckConstraint(
            "compared_source_item_count >= 0",
            name="ck_match_evaluations_nonnegative_source_count",
        ),
        sa.CheckConstraint(
            "length(btrim(rationale)) > 0 AND length(btrim(evaluation_version)) > 0",
            name="ck_match_evaluations_audit_text",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_match_evaluations_source_item_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_match_evaluations_opportunity_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("evaluation_id"),
        sa.UniqueConstraint(
            "evaluation_fingerprint",
            name="uq_match_evaluations_fingerprint",
        ),
    )
    op.create_index(
        "ix_match_evaluations_source_version_time",
        "opportunity_match_evaluations",
        ["source_item_id", "source_item_version", "evaluated_at"],
    )
    op.create_index(
        "ix_match_evaluations_opportunity_version_time",
        "opportunity_match_evaluations",
        ["opportunity_id", "opportunity_version", "evaluated_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_match_evaluations_opportunity_version_time",
        table_name="opportunity_match_evaluations",
    )
    op.drop_index(
        "ix_match_evaluations_source_version_time",
        table_name="opportunity_match_evaluations",
    )
    op.drop_table("opportunity_match_evaluations")
