"""Allow audit revisions for READY cases deferred after a bounded attempt.

Revision ID: 0018_match_resolution_deferred_attempts
Revises: 0017_merge_official_page_reviews_and_match_resolution
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018_match_resolution_deferred_attempts"
down_revision: str | None = "0017_merge_official_page_reviews_and_match_resolution"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Allow an append-only revision when a READY case is safely deferred."""
    op.drop_constraint(
        "ck_match_resolution_case_revisions_event_type",
        "opportunity_match_resolution_case_revisions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_match_resolution_case_revisions_event_type",
        "opportunity_match_resolution_case_revisions",
        "event_type IN ('opened', 'evidence_refreshed', 'reopened', 'evidence_changed', "
        "'reevaluation_deferred', 'resolved', 'superseded')",
    )


def downgrade() -> None:
    """Map deferred audit entries to evidence changes before restoring the old vocabulary."""
    op.execute(
        sa.text(
            "UPDATE opportunity_match_resolution_case_revisions "
            "SET event_type = 'evidence_changed' "
            "WHERE event_type = 'reevaluation_deferred'"
        )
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
