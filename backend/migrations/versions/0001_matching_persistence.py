"""Initial PostgreSQL persistence for match decisions and cannot-link history.

Revision ID: 0001_matching_persistence
Revises:
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_matching_persistence"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "match_candidates",
        sa.Column("candidate_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("opportunity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("opportunity_version", sa.Integer(), nullable=False),
        sa.Column(
            "retrieval_methods",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("retrieval_version", sa.String(length=128), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retrieval_score", sa.Numeric(precision=20, scale=18), nullable=True),
        sa.CheckConstraint(
            "source_item_version >= 1",
            name="ck_match_candidates_positive_source_version",
        ),
        sa.CheckConstraint(
            "opportunity_version >= 1",
            name="ck_match_candidates_positive_opportunity_version",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(retrieval_methods) = 'array' AND "
            "jsonb_array_length(retrieval_methods) > 0",
            name="ck_match_candidates_nonempty_retrieval_methods",
        ),
        sa.CheckConstraint(
            "retrieval_score IS NULL OR (retrieval_score >= 0 AND retrieval_score <= 1)",
            name="ck_match_candidates_retrieval_score",
        ),
        sa.PrimaryKeyConstraint("candidate_id", name="pk_match_candidates"),
    )
    op.create_index(
        "ix_match_candidates_source_item_version",
        "match_candidates",
        ["source_item_id", "source_item_version", "retrieved_at"],
    )
    op.create_index(
        "ix_match_candidates_opportunity_version",
        "match_candidates",
        ["opportunity_id", "opportunity_version", "retrieved_at"],
    )

    op.create_table(
        "opportunity_match_decisions",
        sa.Column("decision_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("opportunity_a_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("opportunity_b_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("outcome", sa.String(length=32), nullable=False),
        sa.Column("basis", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("decided_by", sa.Text(), nullable=False),
        sa.Column("authority", sa.String(length=32), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("similarity_score", sa.Numeric(precision=20, scale=18), nullable=True),
        sa.CheckConstraint(
            "opportunity_a_id <> opportunity_b_id",
            name="ck_match_decisions_distinct_pair",
        ),
        sa.CheckConstraint(
            "opportunity_a_id < opportunity_b_id",
            name="ck_match_decisions_canonical_pair",
        ),
        sa.CheckConstraint(
            "outcome IN ('same_opportunity', 'distinct_opportunity', "
            "'uncertain_match', 'cannot_link')",
            name="ck_match_decisions_outcome",
        ),
        sa.CheckConstraint(
            "authority IN ('deterministic_policy', 'human_review')",
            name="ck_match_decisions_authority",
        ),
        sa.CheckConstraint(
            "similarity_score IS NULL OR (similarity_score >= 0 AND similarity_score <= 1)",
            name="ck_match_decisions_similarity_score",
        ),
        sa.PrimaryKeyConstraint("decision_id", name="pk_opportunity_match_decisions"),
    )
    op.create_index(
        "ix_match_decisions_pair_decided_at",
        "opportunity_match_decisions",
        ["opportunity_a_id", "opportunity_b_id", "decided_at"],
    )

    op.create_table(
        "cannot_link_constraints",
        sa.Column("constraint_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("opportunity_a_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("opportunity_b_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("current_version", sa.Integer(), nullable=False),
        sa.Column("current_status", sa.String(length=16), nullable=False),
        sa.CheckConstraint(
            "opportunity_a_id <> opportunity_b_id",
            name="ck_cannot_link_constraints_distinct_pair",
        ),
        sa.CheckConstraint(
            "opportunity_a_id < opportunity_b_id",
            name="ck_cannot_link_constraints_canonical_pair",
        ),
        sa.CheckConstraint(
            "current_version >= 1",
            name="ck_cannot_link_constraints_positive_version",
        ),
        sa.CheckConstraint(
            "current_status IN ('active', 'released')",
            name="ck_cannot_link_constraints_status",
        ),
        sa.PrimaryKeyConstraint("constraint_id", name="pk_cannot_link_constraints"),
    )
    op.create_index(
        "uq_cannot_link_constraints_active_pair",
        "cannot_link_constraints",
        ["opportunity_a_id", "opportunity_b_id"],
        unique=True,
        postgresql_where=sa.text("current_status = 'active'"),
    )
    op.create_index(
        "ix_cannot_link_constraints_pair",
        "cannot_link_constraints",
        ["opportunity_a_id", "opportunity_b_id"],
    )

    op.create_table(
        "cannot_link_constraint_revisions",
        sa.Column("revision_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("constraint_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("source_decision_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("previous_revision_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.CheckConstraint(
            "version >= 1",
            name="ck_cannot_link_revisions_positive_version",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'released')",
            name="ck_cannot_link_revisions_status",
        ),
        sa.CheckConstraint(
            "(version = 1 AND previous_revision_id IS NULL) OR "
            "(version > 1 AND previous_revision_id IS NOT NULL)",
            name="ck_cannot_link_revisions_predecessor",
        ),
        sa.ForeignKeyConstraint(
            ["constraint_id"],
            ["cannot_link_constraints.constraint_id"],
            name="fk_cannot_link_revisions_constraint_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_decision_id"],
            ["opportunity_match_decisions.decision_id"],
            name="fk_cannot_link_revisions_source_decision_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["constraint_id", "previous_revision_id"],
            [
                "cannot_link_constraint_revisions.constraint_id",
                "cannot_link_constraint_revisions.revision_id",
            ],
            name="fk_cannot_link_revisions_previous",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("revision_id", name="pk_cannot_link_constraint_revisions"),
        sa.UniqueConstraint(
            "constraint_id",
            "version",
            name="uq_cannot_link_revisions_constraint_version",
        ),
        sa.UniqueConstraint(
            "constraint_id",
            "version",
            "status",
            name="uq_cannot_link_revisions_constraint_version_status",
        ),
        sa.UniqueConstraint(
            "constraint_id",
            "revision_id",
            name="uq_cannot_link_revisions_constraint_revision",
        ),
    )
    op.create_foreign_key(
        "fk_cannot_link_constraints_current_revision",
        "cannot_link_constraints",
        "cannot_link_constraint_revisions",
        ["constraint_id", "current_version", "current_status"],
        ["constraint_id", "version", "status"],
        deferrable=True,
        initially="DEFERRED",
    )
    op.create_index(
        "ix_cannot_link_revisions_source_decision",
        "cannot_link_constraint_revisions",
        ["source_decision_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_match_candidates_opportunity_version",
        table_name="match_candidates",
    )
    op.drop_index(
        "ix_match_candidates_source_item_version",
        table_name="match_candidates",
    )
    op.drop_table("match_candidates")
    op.drop_constraint(
        "fk_cannot_link_constraints_current_revision",
        "cannot_link_constraints",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_cannot_link_revisions_source_decision",
        table_name="cannot_link_constraint_revisions",
    )
    op.drop_table("cannot_link_constraint_revisions")
    op.drop_index(
        "ix_cannot_link_constraints_pair",
        table_name="cannot_link_constraints",
    )
    op.drop_index(
        "uq_cannot_link_constraints_active_pair",
        table_name="cannot_link_constraints",
    )
    op.drop_table("cannot_link_constraints")
    op.drop_index(
        "ix_match_decisions_pair_decided_at",
        table_name="opportunity_match_decisions",
    )
    op.drop_table("opportunity_match_decisions")
