"""Index exact approved-host containment lookups in the Source Registry.

Revision ID: 0013_source_hosts_gin
Revises: 0012_page_verification
Create Date: 2026-12-24
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0013_source_hosts_gin"
down_revision: str | None = "0012_page_verification"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_source_authorization_versions_approved_hosts_gin",
        "source_authorization_versions",
        ["approved_hosts"],
        postgresql_using="gin",
        postgresql_ops={"approved_hosts": "jsonb_path_ops"},
    )


def downgrade() -> None:
    op.drop_index(
        "ix_source_authorization_versions_approved_hosts_gin",
        table_name="source_authorization_versions",
    )
