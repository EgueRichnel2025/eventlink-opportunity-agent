"""Persist each source acquisition separately from immutable content versions.

Revision ID: 0003_source_item_observations
Revises: 0002_catalogue_entities
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_source_item_observations"
down_revision: str | None = "0002_catalogue_entities"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source_item_observations",
        sa.Column("observation_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("connector_id", sa.Text(), nullable=False),
        sa.Column("original_url", sa.Text(), nullable=False),
        sa.Column("query_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("job_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_item_version >= 1",
            name="ck_source_item_observations_positive_source_version",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_item_observations_source_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("observation_id", name="pk_source_item_observations"),
    )
    op.create_index(
        "ix_source_item_observations_source_retrieved",
        "source_item_observations",
        ["source_item_id", "retrieved_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_source_item_observations_source_retrieved",
        table_name="source_item_observations",
    )
    op.drop_table("source_item_observations")
