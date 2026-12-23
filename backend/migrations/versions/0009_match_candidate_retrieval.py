"""Index current canonical titles for retrieval-only match candidates.

Revision ID: 0009_match_candidate_retrieval
Revises: 0008_canonical_classification
Create Date: 2026-12-23
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009_match_candidate_retrieval"
down_revision: str | None = "0008_canonical_classification"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_canonical_opportunity_versions_title_trgm "
        "ON canonical_opportunity_versions USING gin (lower(title) gin_trgm_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_canonical_opportunity_versions_title_trgm")
