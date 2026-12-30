"""Persist evidence-change wakeups and ready resolution cases.

Revision ID: 0016_match_resolution_evidence_wakeups
Revises: 0015_match_resolution_cases
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016_match_resolution_evidence_wakeups"
down_revision: str | None = "0015_match_resolution_cases"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Alembic creates version_num as VARCHAR(32), but current and future revision
    # identifiers exceed that limit. Widen it before Alembic writes this revision ID.
    op.alter_column(
        "alembic_version",
        "version_num",
        existing_type=sa.String(length=32),
        type_=sa.String(length=128),
        existing_nullable=False,
    )
    op.drop_constraint(
        "ck_match_resolution_cases_status",
        "opportunity_match_resolution_cases",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_cases_status",
        "opportunity_match_resolution_cases",
        "status IN ('waiting_for_evidence', 'ready_for_reevaluation', 'resolved', 'superseded')",
    )
    op.drop_constraint(
        "ck_match_resolution_cases_lifecycle",
        "opportunity_match_resolution_cases",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_cases_lifecycle",
        "opportunity_match_resolution_cases",
        "(status = 'waiting_for_evidence' AND resume_condition = 'relevant_evidence_changed' "
        "AND closed_at IS NULL AND closure_rationale IS NULL) OR "
        "(status = 'ready_for_reevaluation' AND resume_condition IS NULL "
        "AND closed_at IS NULL AND closure_rationale IS NULL) OR "
        "(status IN ('resolved', 'superseded') AND resume_condition IS NULL "
        "AND closed_at IS NOT NULL AND closure_rationale IS NOT NULL "
        "AND length(btrim(closure_rationale)) > 0)",
    )

    op.drop_constraint(
        "ck_match_resolution_case_revisions_status",
        "opportunity_match_resolution_case_revisions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_case_revisions_status",
        "opportunity_match_resolution_case_revisions",
        "status IN ('waiting_for_evidence', 'ready_for_reevaluation', 'resolved', 'superseded')",
    )
    op.drop_constraint(
        "ck_match_resolution_case_revisions_event_type",
        "opportunity_match_resolution_case_revisions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_case_revisions_event_type",
        "opportunity_match_resolution_case_revisions",
        "event_type IN ('opened', 'evidence_refreshed', 'reopened', 'evidence_changed', "
        "'resolved', 'superseded')",
    )
    op.drop_constraint(
        "ck_match_resolution_case_revisions_lifecycle",
        "opportunity_match_resolution_case_revisions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_case_revisions_lifecycle",
        "opportunity_match_resolution_case_revisions",
        "(status = 'waiting_for_evidence' AND resume_condition = 'relevant_evidence_changed' "
        "AND closure_rationale IS NULL) OR "
        "(status = 'ready_for_reevaluation' AND resume_condition IS NULL "
        "AND closure_rationale IS NULL) OR "
        "(status IN ('resolved', 'superseded') AND resume_condition IS NULL "
        "AND closure_rationale IS NOT NULL AND length(btrim(closure_rationale)) > 0)",
    )

    op.create_table(
        "match_resolution_evidence_changes",
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("source_item_id", sa.Uuid(), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("analyzer_version", sa.String(length=128), nullable=False),
        sa.Column("prompt_version", sa.String(length=128), nullable=False),
        sa.Column("schema_version", sa.String(length=128), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "source_item_version >= 1",
            name="ck_match_resolution_evidence_changes_positive_version",
        ),
        sa.CheckConstraint(
            "length(btrim(analyzer_version)) > 0 AND length(btrim(prompt_version)) > 0 "
            "AND length(btrim(schema_version)) > 0",
            name="ck_match_resolution_evidence_changes_versions_nonblank",
        ),
        sa.CheckConstraint(
            "processed_at IS NULL OR processed_at >= occurred_at",
            name="ck_match_resolution_evidence_changes_monotonic_timestamps",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_match_resolution_evidence_changes_source_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("event_id"),
        sa.UniqueConstraint(
            "source_item_id",
            "source_item_version",
            "analyzer_version",
            "prompt_version",
            "schema_version",
            name="uq_match_resolution_evidence_changes_batch",
        ),
    )
    op.create_index(
        "ix_match_resolution_evidence_changes_pending",
        "match_resolution_evidence_changes",
        ["occurred_at", "event_id"],
        postgresql_where=sa.text("processed_at IS NULL"),
    )


def downgrade() -> None:
    # Preserve the cases and their revision history using the prior lifecycle vocabulary.
    op.execute(
        sa.text(
            "UPDATE opportunity_match_resolution_cases "
            "SET status = 'waiting_for_evidence', "
            "resume_condition = 'relevant_evidence_changed' "
            "WHERE status = 'ready_for_reevaluation'"
        )
    )
    op.execute(
        sa.text(
            "UPDATE opportunity_match_resolution_case_revisions "
            "SET status = 'waiting_for_evidence', "
            "resume_condition = 'relevant_evidence_changed', "
            "event_type = 'evidence_refreshed' "
            "WHERE status = 'ready_for_reevaluation'"
        )
    )
    op.drop_index(
        "ix_match_resolution_evidence_changes_pending",
        table_name="match_resolution_evidence_changes",
    )
    op.drop_table("match_resolution_evidence_changes")
    op.drop_constraint(
        "ck_match_resolution_case_revisions_lifecycle",
        "opportunity_match_resolution_case_revisions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_case_revisions_lifecycle",
        "opportunity_match_resolution_case_revisions",
        "(status = 'waiting_for_evidence' AND resume_condition = 'relevant_evidence_changed' "
        "AND closure_rationale IS NULL) OR "
        "(status IN ('resolved', 'superseded') AND resume_condition IS NULL "
        "AND closure_rationale IS NOT NULL AND length(btrim(closure_rationale)) > 0)",
    )
    op.drop_constraint(
        "ck_match_resolution_case_revisions_event_type",
        "opportunity_match_resolution_case_revisions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_case_revisions_event_type",
        "opportunity_match_resolution_case_revisions",
        "event_type IN ('opened', 'evidence_refreshed', 'reopened', 'resolved', 'superseded')",
    )
    op.drop_constraint(
        "ck_match_resolution_case_revisions_status",
        "opportunity_match_resolution_case_revisions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_case_revisions_status",
        "opportunity_match_resolution_case_revisions",
        "status IN ('waiting_for_evidence', 'resolved', 'superseded')",
    )
    op.drop_constraint(
        "ck_match_resolution_cases_lifecycle",
        "opportunity_match_resolution_cases",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_cases_lifecycle",
        "opportunity_match_resolution_cases",
        "(status = 'waiting_for_evidence' AND resume_condition = 'relevant_evidence_changed' "
        "AND closed_at IS NULL AND closure_rationale IS NULL) OR "
        "(status IN ('resolved', 'superseded') AND resume_condition IS NULL "
        "AND closed_at IS NOT NULL AND closure_rationale IS NOT NULL "
        "AND length(btrim(closure_rationale)) > 0)",
    )
    op.drop_constraint(
        "ck_match_resolution_cases_status",
        "opportunity_match_resolution_cases",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_cases_status",
        "opportunity_match_resolution_cases",
        "status IN ('waiting_for_evidence', 'resolved', 'superseded')",
    )
