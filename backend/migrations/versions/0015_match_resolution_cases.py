"""Persist autonomous identity-resolution cases and immutable lifecycle revisions.

Revision ID: 0015_match_resolution_cases
Revises: 0014_match_evaluation_history
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015_match_resolution_cases"
down_revision: str | None = "0014_match_evaluation_history"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "opportunity_match_resolution_cases",
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("case_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("source_item_id", sa.Uuid(), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("opportunity_id", sa.Uuid(), nullable=False),
        sa.Column("opportunity_version", sa.Integer(), nullable=False),
        sa.Column("current_evaluation_id", sa.Uuid(), nullable=False),
        sa.Column("trigger_reason", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("resume_condition", sa.String(length=64), nullable=True),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closure_rationale", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "length(case_fingerprint) = 64",
            name="ck_match_resolution_cases_fingerprint_length",
        ),
        sa.CheckConstraint(
            "source_item_version >= 1 AND opportunity_version >= 1 AND revision >= 1",
            name="ck_match_resolution_cases_positive_versions",
        ),
        sa.CheckConstraint(
            "updated_at >= opened_at AND (closed_at IS NULL OR closed_at >= updated_at)",
            name="ck_match_resolution_cases_monotonic_timestamps",
        ),
        sa.CheckConstraint(
            "status IN ('waiting_for_evidence', 'resolved', 'superseded')",
            name="ck_match_resolution_cases_status",
        ),
        sa.CheckConstraint(
            "trigger_reason IN ('internal_identity_conflict', "
            "'identity_evidence_unresolved', 'identity_evidence_missing')",
            name="ck_match_resolution_cases_trigger_reason",
        ),
        sa.CheckConstraint(
            "(status = 'waiting_for_evidence' "
            "AND resume_condition = 'relevant_evidence_changed' "
            "AND closed_at IS NULL AND closure_rationale IS NULL) OR "
            "(status IN ('resolved', 'superseded') "
            "AND resume_condition IS NULL AND closed_at IS NOT NULL "
            "AND closure_rationale IS NOT NULL AND length(btrim(closure_rationale)) > 0)",
            name="ck_match_resolution_cases_lifecycle",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_match_resolution_cases_source_item_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_match_resolution_cases_opportunity_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["current_evaluation_id"],
            ["opportunity_match_evaluations.evaluation_id"],
            name="fk_match_resolution_cases_current_evaluation",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("case_id"),
        sa.UniqueConstraint(
            "case_fingerprint",
            name="uq_match_resolution_cases_fingerprint",
        ),
        sa.UniqueConstraint(
            "source_item_id",
            "source_item_version",
            "opportunity_id",
            "opportunity_version",
            name="uq_match_resolution_cases_candidate_pair",
        ),
    )
    op.create_index(
        "ix_match_resolution_cases_waiting_updated",
        "opportunity_match_resolution_cases",
        ["status", "updated_at"],
        postgresql_where=sa.text("status = 'waiting_for_evidence'"),
    )
    op.create_index(
        "ix_match_resolution_cases_source_pair",
        "opportunity_match_resolution_cases",
        ["source_item_id", "opportunity_id", "status"],
    )

    op.create_table(
        "opportunity_match_resolution_case_revisions",
        sa.Column("revision_id", sa.Uuid(), nullable=False),
        sa.Column("case_id", sa.Uuid(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("evaluation_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("trigger_reason", sa.String(length=64), nullable=False),
        sa.Column("resume_condition", sa.String(length=64), nullable=True),
        sa.Column("closure_rationale", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "revision >= 1",
            name="ck_match_resolution_case_revisions_positive_revision",
        ),
        sa.CheckConstraint(
            "event_type IN ('opened', 'evidence_refreshed', 'reopened', 'resolved', 'superseded')",
            name="ck_match_resolution_case_revisions_event_type",
        ),
        sa.CheckConstraint(
            "status IN ('waiting_for_evidence', 'resolved', 'superseded')",
            name="ck_match_resolution_case_revisions_status",
        ),
        sa.CheckConstraint(
            "trigger_reason IN ('internal_identity_conflict', "
            "'identity_evidence_unresolved', 'identity_evidence_missing')",
            name="ck_match_resolution_case_revisions_trigger_reason",
        ),
        sa.CheckConstraint(
            "(status = 'waiting_for_evidence' "
            "AND resume_condition = 'relevant_evidence_changed' "
            "AND closure_rationale IS NULL) OR "
            "(status IN ('resolved', 'superseded') "
            "AND resume_condition IS NULL AND closure_rationale IS NOT NULL "
            "AND length(btrim(closure_rationale)) > 0)",
            name="ck_match_resolution_case_revisions_lifecycle",
        ),
        sa.ForeignKeyConstraint(
            ["case_id"],
            ["opportunity_match_resolution_cases.case_id"],
            name="fk_match_resolution_case_revisions_case",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["evaluation_id"],
            ["opportunity_match_evaluations.evaluation_id"],
            name="fk_match_resolution_case_revisions_evaluation",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("revision_id"),
        sa.UniqueConstraint(
            "case_id",
            "revision",
            name="uq_match_resolution_case_revisions_case_revision",
        ),
    )
    op.create_index(
        "ix_match_resolution_case_revisions_evaluation",
        "opportunity_match_resolution_case_revisions",
        ["evaluation_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_match_resolution_case_revisions_evaluation",
        table_name="opportunity_match_resolution_case_revisions",
    )
    op.drop_table("opportunity_match_resolution_case_revisions")
    op.drop_index(
        "ix_match_resolution_cases_source_pair",
        table_name="opportunity_match_resolution_cases",
    )
    op.drop_index(
        "ix_match_resolution_cases_waiting_updated",
        table_name="opportunity_match_resolution_cases",
    )
    op.drop_table("opportunity_match_resolution_cases")
