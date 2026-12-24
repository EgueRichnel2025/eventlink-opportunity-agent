"""Bind public web page fetch permissions to explicit exact hostnames.

Revision ID: 0011_source_authorization_hosts
Revises: 0010_application_fields
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011_source_authorization_hosts"
down_revision: str | None = "0010_application_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "source_authorization_versions",
        sa.Column(
            "approved_hosts",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_source_authorization_versions_approved_hosts_array",
        "source_authorization_versions",
        "jsonb_typeof(approved_hosts) = 'array'",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_source_authorization_versions_approved_hosts_array",
        "source_authorization_versions",
        type_="check",
    )
    op.drop_column("source_authorization_versions", "approved_hosts")
