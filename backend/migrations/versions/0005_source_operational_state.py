"""Persist the latest technical availability observation for registered sources.
Revision ID: 0005_source_operational_state
Revises: 0004_source_auth_registry
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_source_operational_state"
down_revision: str | None = "0004_source_auth_registry"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source_operational_states",
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("observed_by", sa.Text(), nullable=False),
        sa.Column("change_reason", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "status IN ('ENABLED', 'DEGRADED', 'RATE_LIMITED', 'AUTH_REQUIRED', "
            "'UNAVAILABLE', 'DISABLED')",
            name="ck_source_operational_states_status",
        ),
        sa.CheckConstraint("version >= 1", name="ck_source_operational_states_positive_version"),
        sa.CheckConstraint(
            "length(btrim(observed_by)) > 0 AND length(btrim(change_reason)) > 0",
            name="ck_source_operational_states_audit_evidence",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["source_authorizations.source_id"],
            name="fk_source_operational_states_source",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("source_id", name="pk_source_operational_states"),
    )
    op.create_index("ix_source_operational_states_status", "source_operational_states", ["status"])


def downgrade() -> None:
    op.drop_index("ix_source_operational_states_status", table_name="source_operational_states")
    op.drop_table("source_operational_states")
