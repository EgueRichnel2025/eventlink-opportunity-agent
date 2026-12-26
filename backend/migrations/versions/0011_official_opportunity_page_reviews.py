"""Persist official-provider review evidence and field-level comparison outcomes.

Revision ID: 0011_official_page_reviews
Revises: 0010_application_fields
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0011_official_page_reviews"
down_revision: str | None = "0010_application_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "official_opportunity_page_reviews",
        sa.Column("review_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("official_source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("rss_source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("requested_url", sa.Text(), nullable=False),
        sa.Column("expected_hostname", sa.Text(), nullable=False),
        sa.Column("final_url", sa.Text(), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("http_status", sa.Integer(), nullable=False),
        sa.Column("content_type", sa.Text(), nullable=False),
        sa.Column("bytes_received", sa.Integer(), nullable=False),
        sa.Column("official_analyzer_version", sa.Text(), nullable=False),
        sa.Column("rss_analyzer_version", sa.Text(), nullable=False),
        sa.Column("rss_prompt_version", sa.Text(), nullable=False),
        sa.Column("rss_schema_version", sa.Text(), nullable=False),
        sa.Column(
            "official_assessments",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("comparisons", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.CheckConstraint(
            "source_item_version >= 1",
            name="ck_official_page_reviews_positive_item_version",
        ),
        sa.CheckConstraint(
            "official_source_id <> rss_source_id",
            name="ck_official_page_reviews_distinct_sources",
        ),
        sa.CheckConstraint("http_status = 200", name="ck_official_page_reviews_success_status"),
        sa.CheckConstraint(
            "content_type = 'text/html'",
            name="ck_official_page_reviews_html_content_type",
        ),
        sa.CheckConstraint(
            "bytes_received >= 0",
            name="ck_official_page_reviews_nonnegative_bytes",
        ),
        sa.CheckConstraint(
            "reviewed_at >= fetched_at",
            name="ck_official_page_reviews_review_time_order",
        ),
        sa.CheckConstraint(
            "requested_url LIKE 'https://%' AND final_url LIKE 'https://%' "
            "AND requested_url = final_url",
            name="ck_official_page_reviews_https_same_url",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(official_assessments) = 'array'",
            name="ck_official_page_reviews_assessments_array",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(comparisons) = 'array'",
            name="ck_official_page_reviews_comparisons_array",
        ),
        sa.CheckConstraint(
            "length(btrim(expected_hostname)) > 0 "
            "AND length(btrim(official_analyzer_version)) > 0 "
            "AND length(btrim(rss_analyzer_version)) > 0 "
            "AND length(btrim(rss_prompt_version)) > 0 "
            "AND length(btrim(rss_schema_version)) > 0",
            name="ck_official_page_reviews_nonblank_metadata",
        ),
        sa.ForeignKeyConstraint(
            ["official_source_id"],
            ["source_authorizations.source_id"],
            name="fk_official_page_reviews_provider_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["rss_source_id"],
            ["source_authorizations.source_id"],
            name="fk_official_page_reviews_rss_source",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_official_page_reviews_rss_item_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("review_id", name="pk_official_opportunity_page_reviews"),
    )
    op.create_index(
        "ix_official_page_reviews_provider_source_reviewed",
        "official_opportunity_page_reviews",
        ["official_source_id", "reviewed_at"],
    )
    op.create_index(
        "ix_official_page_reviews_rss_item_version",
        "official_opportunity_page_reviews",
        ["source_item_id", "source_item_version"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_official_page_reviews_rss_item_version",
        table_name="official_opportunity_page_reviews",
    )
    op.drop_index(
        "ix_official_page_reviews_provider_source_reviewed",
        table_name="official_opportunity_page_reviews",
    )
    op.drop_table("official_opportunity_page_reviews")
