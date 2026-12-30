"""Persist governed identity-evidence acquisition attempts and retry metadata.

Revision ID: 0019_match_resolution_acquisition_attempts
Revises: 0018_match_resolution_deferred_attempts
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0019_match_resolution_acquisition_attempts"
down_revision: str | None = "0018_match_resolution_deferred_attempts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the durable, case/source-scoped acquisition attempt ledger."""
    op.create_table(
        "match_resolution_acquisition_attempts",
        sa.Column("attempt_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_revision", sa.Integer(), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("connector_id", sa.String(length=128), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("keyword_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("outcome", sa.String(length=32), nullable=True),
        sa.Column("result_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("error_code", sa.String(length=128), nullable=True),
        sa.CheckConstraint(
            "case_revision >= 1 AND attempt_number >= 1 AND result_count >= 0",
            name="ck_match_resolution_acquisition_positive_counters",
        ),
        sa.CheckConstraint(
            "length(keyword_fingerprint) = 64 AND length(btrim(connector_id)) > 0",
            name="ck_match_resolution_acquisition_identity",
        ),
        sa.CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at",
            name="ck_match_resolution_acquisition_timestamps",
        ),
        sa.CheckConstraint(
            "retry_at IS NULL OR (outcome = 'transient_failure' AND completed_at IS NOT NULL "
            "AND retry_at > completed_at)",
            name="ck_match_resolution_acquisition_retry_time",
        ),
        sa.CheckConstraint(
            "(outcome IS NULL AND completed_at IS NULL AND error_code IS NULL) OR "
            "(outcome = 'completed' AND completed_at IS NOT NULL AND result_count > 0 "
            "AND error_code IS NULL AND retry_at IS NULL) OR "
            "(outcome = 'no_results' AND completed_at IS NOT NULL AND result_count = 0 "
            "AND error_code IS NULL AND retry_at IS NULL) OR "
            "(outcome IN ('denied', 'transient_failure', 'permanent_failure') "
            "AND completed_at IS NOT NULL AND result_count = 0 "
            "AND error_code IS NOT NULL AND length(btrim(error_code)) > 0)",
            name="ck_match_resolution_acquisition_outcome",
        ),
        sa.ForeignKeyConstraint(
            ["case_id"],
            ["opportunity_match_resolution_cases.case_id"],
            name="fk_match_resolution_acquisition_case",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("attempt_id"),
        sa.UniqueConstraint(
            "case_id",
            "source_id",
            "attempt_number",
            name="uq_match_resolution_acquisition_case_source_attempt",
        ),
    )
    op.create_index(
        "ix_match_resolution_acquisition_case_source_started",
        "match_resolution_acquisition_attempts",
        ["case_id", "source_id", "started_at"],
        unique=False,
    )
    op.create_index(
        "ix_match_resolution_acquisition_source_started",
        "match_resolution_acquisition_attempts",
        ["source_id", "started_at"],
        unique=False,
    )


def downgrade() -> None:
    """Remove attempt history before the acquisition workflow is rolled back."""
    op.drop_index(
        "ix_match_resolution_acquisition_source_started",
        table_name="match_resolution_acquisition_attempts",
    )
    op.drop_index(
        "ix_match_resolution_acquisition_case_source_started",
        table_name="match_resolution_acquisition_attempts",
    )
    op.drop_table("match_resolution_acquisition_attempts")
