"""Merge official-provider reviews and match-resolution migration branches.

Revision ID: 0017_merge_official_page_reviews_and_match_resolution
Revises: 0011_official_page_reviews, 0016_match_resolution_evidence_wakeups
Create Date: 2026-12-26
"""

from collections.abc import Sequence

revision: str = "0017_merge_official_page_reviews_and_match_resolution"
down_revision: str | Sequence[str] | None = (
    "0011_official_page_reviews",
    "0016_match_resolution_evidence_wakeups",
)
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Unify the two already-applied migration branches."""


def downgrade() -> None:
    """Keep the merge revision as a no-op; downgrade its parent branches normally."""
