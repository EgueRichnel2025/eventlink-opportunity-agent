"""Persist source authorization state and immutable governance decisions.

Revision ID: 0004_source_auth_registry
Revises: 0003_source_item_observations
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_source_auth_registry"
down_revision: str | None = "0003_source_item_observations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source_authorizations",
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("current_version", sa.Integer(), nullable=False),
        sa.Column("current_status", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "current_version >= 1",
            name="ck_source_authorizations_positive_current_version",
        ),
        sa.PrimaryKeyConstraint("source_id", name="pk_source_authorizations"),
    )
    op.create_index(
        "ix_source_authorizations_current_status",
        "source_authorizations",
        ["current_status"],
    )

    op.create_table(
        "source_authorization_versions",
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("governance_status", sa.Text(), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=False),
        sa.Column("approved_scope", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("policy_reference", sa.Text(), nullable=True),
        sa.Column("policy_version", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_by", sa.Text(), nullable=False),
        sa.Column("change_reason", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "version >= 1",
            name="ck_source_authorization_versions_positive_version",
        ),
        sa.CheckConstraint(
            "governance_status IN ('APPROVED', 'REVIEW_REQUIRED', 'SUSPENDED', 'REJECTED')",
            name="ck_source_authorization_versions_status",
        ),
        sa.CheckConstraint(
            "approved_scope IS NULL OR jsonb_typeof(approved_scope) = 'array'",
            name="ck_source_authorization_versions_scope_array",
        ),
        sa.CheckConstraint(
            "(governance_status = 'APPROVED' AND approved_scope IS NOT NULL "
            "AND policy_reference IS NOT NULL AND policy_version IS NOT NULL "
            "AND reviewed_at IS NOT NULL) OR governance_status <> 'APPROVED'",
            name="ck_source_authorization_versions_approval_evidence",
        ),
        sa.CheckConstraint(
            "length(btrim(decided_by)) > 0 AND length(btrim(change_reason)) > 0",
            name="ck_source_authorization_versions_audit_evidence",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["source_authorizations.source_id"],
            name="fk_source_authorization_versions_source",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "source_id",
            "version",
            name="pk_source_authorization_versions",
        ),
        sa.UniqueConstraint(
            "source_id",
            "version",
            "governance_status",
            name="uq_source_authorization_versions_version_status",
        ),
    )
    op.create_index(
        "ix_source_authorization_versions_review_due",
        "source_authorization_versions",
        ["review_due_at"],
        postgresql_where=sa.text("review_due_at IS NOT NULL"),
    )
    op.create_foreign_key(
        "fk_source_authorizations_current_version",
        "source_authorizations",
        "source_authorization_versions",
        ["source_id", "current_version", "current_status"],
        ["source_id", "version", "governance_status"],
        ondelete="RESTRICT",
        deferrable=True,
        initially="DEFERRED",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_source_authorizations_current_version",
        "source_authorizations",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_source_authorization_versions_review_due",
        table_name="source_authorization_versions",
    )
    op.drop_table("source_authorization_versions")
    op.drop_index(
        "ix_source_authorizations_current_status",
        table_name="source_authorizations",
    )
    op.drop_table("source_authorizations")
