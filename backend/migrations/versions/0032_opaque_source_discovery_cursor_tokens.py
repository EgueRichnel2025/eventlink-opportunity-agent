"""Persist opaque provider continuation tokens for source discovery.

Revision ID: 0032_opaque_source_discovery_cursor_tokens
Revises: 0031_job_history_controlled_purge
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0032_opaque_source_discovery_cursor_tokens"
down_revision: str | None = "0031_job_history_controlled_purge"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add an optional opaque continuation token while preserving offset cursors."""
    op.add_column(
        "source_discovery_cursors",
        sa.Column("next_cursor_token", sa.String(length=4096), nullable=True),
    )
    op.create_check_constraint(
        "ck_source_discovery_cursors_cursor_token_length",
        "source_discovery_cursors",
        "next_cursor_token IS NULL OR length(next_cursor_token) BETWEEN 1 AND 4096",
    )


def downgrade() -> None:
    """Remove opaque continuation state; existing offset pagination remains intact."""
    op.drop_constraint(
        "ck_source_discovery_cursors_cursor_token_length",
        "source_discovery_cursors",
        type_="check",
    )
    op.drop_column("source_discovery_cursors", "next_cursor_token")
