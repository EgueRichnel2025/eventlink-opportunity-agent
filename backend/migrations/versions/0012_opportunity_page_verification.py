"""Persist opportunity page inspection outcomes and human review decisions.

Revision ID: 0012_opportunity_page_verification
Revises: 0011_source_authorization_hosts
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_opportunity_page_verification"
down_revision: str | None = "0011_source_authorization_hosts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "opportunity_page_verifications",
        sa.Column("verification_id", sa.Uuid(), nullable=False),
        sa.Column("opportunity_id", sa.Uuid(), nullable=False),
        sa.Column("opportunity_version", sa.Integer(), nullable=False),
        sa.Column("requested_url", sa.Text(), nullable=False),
        sa.Column("destination_host", sa.Text(), nullable=False),
        sa.Column("operator_source_id", sa.Uuid(), nullable=True),
        sa.Column("page_source_item_id", sa.Uuid(), nullable=True),
        sa.Column("page_source_item_version", sa.Integer(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("status_reason", sa.Text(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "opportunity_version >= 1",
            name="ck_opportunity_page_verifications_positive_opportunity_version",
        ),
        sa.CheckConstraint(
            "status IN ('UNCONFIRMED', 'INACCESSIBLE', 'AMBIGUOUS', 'BLOCKED')",
            name="ck_opportunity_page_verifications_status",
        ),
        sa.CheckConstraint(
            "length(btrim(status_reason)) > 0",
            name="ck_opportunity_page_verifications_reason_nonempty",
        ),
        sa.CheckConstraint(
            "(page_source_item_id IS NULL AND page_source_item_version IS NULL) OR "
            "(page_source_item_id IS NOT NULL AND page_source_item_version IS NOT NULL "
            "AND page_source_item_version >= 1)",
            name="ck_opportunity_page_verifications_page_source_pair",
        ),
        sa.CheckConstraint(
            "status <> 'UNCONFIRMED' OR "
            "(operator_source_id IS NOT NULL AND page_source_item_id IS NOT NULL)",
            name="ck_opportunity_page_verifications_success_has_evidence",
        ),
        sa.CheckConstraint(
            "status <> 'AMBIGUOUS' OR operator_source_id IS NULL",
            name="ck_opportunity_page_verifications_ambiguous_no_operator",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_opportunity_page_verifications_opportunity_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["page_source_item_id", "page_source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_opportunity_page_verifications_page_source_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["operator_source_id"],
            ["source_authorizations.source_id"],
            name="fk_opportunity_page_verifications_operator_source",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("verification_id"),
    )
    op.create_index(
        "ix_opportunity_page_verifications_opportunity_observed",
        "opportunity_page_verifications",
        ["opportunity_id", "opportunity_version", "observed_at"],
    )
    op.create_index(
        "ix_opportunity_page_verifications_page_source",
        "opportunity_page_verifications",
        ["page_source_item_id", "page_source_item_version"],
    )

    op.create_table(
        "opportunity_page_review_decisions",
        sa.Column("decision_id", sa.Uuid(), nullable=False),
        sa.Column("verification_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.Text(), nullable=False),
        sa.Column("reviewer_reference", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "decision IN ('CONFIRMED', 'REJECTED', 'NEEDS_MORE_EVIDENCE')",
            name="ck_opportunity_page_review_decisions_decision",
        ),
        sa.CheckConstraint(
            "length(btrim(reviewer_reference)) > 0 AND length(btrim(rationale)) > 0",
            name="ck_opportunity_page_review_decisions_audit_nonempty",
        ),
        sa.ForeignKeyConstraint(
            ["verification_id"],
            ["opportunity_page_verifications.verification_id"],
            name="fk_opportunity_page_review_decisions_verification",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("decision_id"),
    )
    op.create_index(
        "ix_opportunity_page_review_decisions_verification_decided",
        "opportunity_page_review_decisions",
        ["verification_id", "decided_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_opportunity_page_review_decisions_verification_decided",
        table_name="opportunity_page_review_decisions",
    )
    op.drop_table("opportunity_page_review_decisions")
    op.drop_index(
        "ix_opportunity_page_verifications_page_source",
        table_name="opportunity_page_verifications",
    )
    op.drop_index(
        "ix_opportunity_page_verifications_opportunity_observed",
        table_name="opportunity_page_verifications",
    )
    op.drop_table("opportunity_page_verifications")
