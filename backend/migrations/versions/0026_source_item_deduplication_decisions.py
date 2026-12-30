"""Persist immutable pre-canonical Source Item deduplication decisions.

Revision ID: 0026_source_item_deduplication_decisions
Revises: 0025_source_item_validation_assessments
Create Date: 2026-12-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0026_source_item_deduplication_decisions"
down_revision: str | None = "0025_source_item_validation_assessments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create an empty append-only table; no existing source or canonical rows are changed."""
    op.create_table(
        "source_item_deduplication_decisions",
        sa.Column("decision_id", sa.Uuid(), nullable=False),
        sa.Column("evaluation_key", sa.Text(), nullable=False),
        sa.Column("source_item_id", sa.Uuid(), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("validation_assessment_id", sa.Uuid(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("selected_opportunity_id", sa.Uuid(), nullable=True),
        sa.Column("selected_opportunity_version", sa.Integer(), nullable=True),
        sa.Column("candidates_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("basis_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("reasons_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("strategy_version", sa.Text(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_item_version >= 1",
            name="ck_source_item_deduplication_positive_version",
        ),
        sa.CheckConstraint(
            "outcome IN ('CREATE_NEW', 'LINK_TO_EXISTING', 'AMBIGUOUS', 'REVIEW_REQUIRED')",
            name="ck_source_item_deduplication_outcome",
        ),
        sa.CheckConstraint(
            "evaluation_key ~ '^[a-f0-9]{64}$'",
            name="ck_source_item_deduplication_evaluation_key",
        ),
        sa.CheckConstraint(
            "length(btrim(strategy_version)) > 0",
            name="ck_source_item_deduplication_strategy_nonblank",
        ),
        sa.CheckConstraint(
            "(selected_opportunity_id IS NULL AND selected_opportunity_version IS NULL) OR "
            "(selected_opportunity_id IS NOT NULL AND selected_opportunity_version >= 1)",
            name="ck_source_item_deduplication_target_binding",
        ),
        sa.CheckConstraint(
            "(outcome = 'LINK_TO_EXISTING' AND selected_opportunity_id IS NOT NULL) OR "
            "(outcome <> 'LINK_TO_EXISTING' AND selected_opportunity_id IS NULL)",
            name="ck_source_item_deduplication_link_target",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(candidates_json) = 'array' AND "
            "jsonb_typeof(reasons_json) = 'array' AND "
            "jsonb_typeof(basis_json) = 'array'",
            name="ck_source_item_deduplication_json_arrays",
        ),
        sa.CheckConstraint(
            "outcome NOT IN ('AMBIGUOUS', 'REVIEW_REQUIRED') OR "
            "jsonb_array_length(reasons_json) > 0",
            name="ck_source_item_deduplication_nonterminal_reason",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_item_deduplication_source_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["validation_assessment_id"],
            ["source_item_validation_assessments.assessment_id"],
            name="fk_source_item_deduplication_validation_assessment",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["selected_opportunity_id", "selected_opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_source_item_deduplication_target_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("decision_id", name="pk_source_item_deduplication_decisions"),
        sa.UniqueConstraint(
            "evaluation_key",
            name="uq_source_item_deduplication_evaluation_key",
        ),
    )
    op.create_index(
        "ix_source_item_deduplication_source_history",
        "source_item_deduplication_decisions",
        ["source_item_id", "source_item_version", "evaluated_at"],
    )
    op.create_index(
        "ix_source_item_deduplication_outcome_history",
        "source_item_deduplication_decisions",
        ["outcome", "evaluated_at"],
    )


def downgrade() -> None:
    """Drop only the new append-only decision history table."""
    op.drop_index(
        "ix_source_item_deduplication_outcome_history",
        table_name="source_item_deduplication_decisions",
    )
    op.drop_index(
        "ix_source_item_deduplication_source_history",
        table_name="source_item_deduplication_decisions",
    )
    op.drop_table("source_item_deduplication_decisions")
