"""Persist reviewed source authority grants per category and fact field.

Revision ID: 0022_source_field_authority_grants
Revises: 0021_opportunity_validation_assessments
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0022_source_field_authority_grants"
down_revision: str | None = "0021_opportunity_validation_assessments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add an empty-by-default authority declaration without changing old approvals."""
    op.add_column(
        "source_authorization_versions",
        sa.Column(
            "authoritative_fields",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.create_check_constraint(
        "ck_source_authorization_versions_authoritative_fields_array",
        "source_authorization_versions",
        "jsonb_typeof(authoritative_fields) = 'array'",
    )


def downgrade() -> None:
    """Remove field authority declarations while preserving prior access permissions."""
    op.drop_constraint(
        "ck_source_authorization_versions_authoritative_fields_array",
        "source_authorization_versions",
        type_="check",
    )
    op.drop_column("source_authorization_versions", "authoritative_fields")
