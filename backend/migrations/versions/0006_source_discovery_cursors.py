"""Persist resumable pagination state for source discovery jobs.
Revision ID: 0006_source_discovery_cursors
Revises: 0005_source_operational_state
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_source_discovery_cursors"
down_revision: str | None = "0005_source_operational_state"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source_discovery_cursors",
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("query_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("next_start_record_num", sa.Integer(), nullable=False),
        sa.Column("total_results", sa.Integer(), nullable=False),
        sa.Column("last_page_start_record_num", sa.Integer(), nullable=False),
        sa.Column("last_page_size", sa.Integer(), nullable=False),
        sa.Column("last_page_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "next_start_record_num >= 0", name="ck_source_discovery_cursors_next_offset"
        ),
        sa.CheckConstraint(
            "total_results >= 0", name="ck_source_discovery_cursors_total_results"
        ),
        sa.CheckConstraint(
            "last_page_start_record_num >= 0", name="ck_source_discovery_cursors_page_offset"
        ),
        sa.CheckConstraint(
            "last_page_size >= 0", name="ck_source_discovery_cursors_page_size"
        ),
        sa.CheckConstraint(
            "length(query_fingerprint) = 64",
            name="ck_source_discovery_cursors_query_fingerprint",
        ),
        sa.CheckConstraint(
            "length(last_page_fingerprint) = 64",
            name="ck_source_discovery_cursors_page_fingerprint",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["source_authorizations.source_id"],
            name="fk_source_discovery_cursors_source",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "source_id", "query_fingerprint", name="pk_source_discovery_cursors"
        ),
    )
    op.create_index(
        "ix_source_discovery_cursors_updated_at",
        "source_discovery_cursors",
        ["updated_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_source_discovery_cursors_updated_at", table_name="source_discovery_cursors")
    op.drop_table("source_discovery_cursors")
