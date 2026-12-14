"""Persist source publications and canonical opportunity version histories.

Revision ID: 0002_catalogue_entities
Revises: 0001_matching_persistence
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_catalogue_entities"
down_revision: str | None = "0001_matching_persistence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source_items",
        sa.Column("source_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("external_item_id", sa.Text(), nullable=True),
        sa.Column("canonical_url", sa.Text(), nullable=True),
        sa.Column("current_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "current_version >= 1",
            name="ck_source_items_positive_current_version",
        ),
        sa.CheckConstraint(
            "(external_item_id IS NOT NULL AND length(btrim(external_item_id)) > 0) "
            "OR canonical_url IS NOT NULL",
            name="ck_source_items_has_publication_identity",
        ),
        sa.PrimaryKeyConstraint("source_item_id", name="pk_source_items"),
    )
    op.create_index(
        "uq_source_items_source_external_id",
        "source_items",
        ["source_id", "external_item_id"],
        unique=True,
        postgresql_where=sa.text("external_item_id IS NOT NULL"),
    )
    op.create_index(
        "uq_source_items_source_url_without_external_id",
        "source_items",
        ["source_id", "canonical_url"],
        unique=True,
        postgresql_where=sa.text("external_item_id IS NULL AND canonical_url IS NOT NULL"),
    )

    op.create_table(
        "source_item_versions",
        sa.Column("source_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("connector_id", sa.Text(), nullable=False),
        sa.Column("original_url", sa.Text(), nullable=False),
        sa.Column("query_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("job_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_fingerprint", sa.Text(), nullable=True),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("snippet", sa.Text(), nullable=True),
        sa.Column("normalized_text", sa.Text(), nullable=True),
        sa.Column("author_label", sa.Text(), nullable=True),
        sa.Column("raw_content_ref", sa.Text(), nullable=True),
        sa.Column("content_type", sa.Text(), nullable=True),
        sa.Column("language_code", sa.Text(), nullable=True),
        sa.Column("published_at_date", sa.Date(), nullable=True),
        sa.Column("published_at_instant", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_updated_at_date", sa.Date(), nullable=True),
        sa.Column("source_updated_at_instant", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "completeness",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.CheckConstraint(
            "version >= 1",
            name="ck_source_item_versions_positive_version",
        ),
        sa.CheckConstraint(
            "content_fingerprint IS NULL OR content_fingerprint ~ '^[A-Fa-f0-9]{64}$'",
            name="ck_source_item_versions_sha256_fingerprint",
        ),
        sa.CheckConstraint(
            "NOT (published_at_date IS NOT NULL AND published_at_instant IS NOT NULL)",
            name="ck_source_item_versions_published_at_precision",
        ),
        sa.CheckConstraint(
            "NOT (source_updated_at_date IS NOT NULL AND source_updated_at_instant IS NOT NULL)",
            name="ck_source_item_versions_source_updated_at_precision",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(completeness) = 'object'",
            name="ck_source_item_versions_completeness_object",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id"],
            ["source_items.source_item_id"],
            name="fk_source_item_versions_source_item",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "source_item_id",
            "version",
            name="pk_source_item_versions",
        ),
    )
    op.create_index(
        "ix_source_item_versions_fingerprint",
        "source_item_versions",
        ["content_fingerprint"],
    )
    op.create_index(
        "ix_source_item_versions_retrieved_at",
        "source_item_versions",
        ["retrieved_at"],
    )

    # The stable identity points to its current immutable version. This FK is
    # deferred because initial aggregate + version rows are inserted together.
    op.create_foreign_key(
        "fk_source_items_current_version",
        "source_items",
        "source_item_versions",
        ["source_item_id", "current_version"],
        ["source_item_id", "version"],
        ondelete="RESTRICT",
        deferrable=True,
        initially="DEFERRED",
    )

    op.create_table(
        "canonical_opportunities",
        sa.Column("opportunity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("current_version", sa.Integer(), nullable=False),
        sa.Column("current_status", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "current_version >= 1",
            name="ck_canonical_opportunities_positive_current_version",
        ),
        sa.PrimaryKeyConstraint(
            "opportunity_id",
            name="pk_canonical_opportunities",
        ),
    )

    op.create_table(
        "canonical_opportunity_versions",
        sa.Column("opportunity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("organizer", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status_evidence_reference", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "version >= 1",
            name="ck_canonical_opportunity_versions_positive_version",
        ),
        sa.CheckConstraint(
            "status IN ('CANDIDATE', 'REVIEW_REQUIRED', 'PUBLISHABLE', 'ACTIVE', "
            "'EXPIRED', 'CANCELLED', 'REJECTED', 'ARCHIVED')",
            name="ck_canonical_opportunity_versions_status",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id"],
            ["canonical_opportunities.opportunity_id"],
            name="fk_canonical_opportunity_versions_opportunity",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "opportunity_id",
            "version",
            name="pk_canonical_opportunity_versions",
        ),
        sa.UniqueConstraint(
            "opportunity_id",
            "version",
            "status",
            name="uq_canonical_opportunity_versions_version_status",
        ),
    )
    op.create_index(
        "ix_canonical_opportunity_versions_status_updated",
        "canonical_opportunity_versions",
        ["status", "updated_at"],
    )

    op.create_foreign_key(
        "fk_canonical_opportunities_current_version",
        "canonical_opportunities",
        "canonical_opportunity_versions",
        ["opportunity_id", "current_version", "current_status"],
        ["opportunity_id", "version", "status"],
        ondelete="RESTRICT",
        deferrable=True,
        initially="DEFERRED",
    )

    op.create_table(
        "canonical_opportunity_source_links",
        sa.Column("opportunity_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("attached_in_version", sa.Integer(), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("attached_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "attached_in_version >= 1 AND source_item_version >= 1",
            name="ck_opportunity_source_links_positive_versions",
        ),
        sa.ForeignKeyConstraint(
            ["opportunity_id", "attached_in_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_opportunity_source_links_opportunity_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_opportunity_source_links_source_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "opportunity_id",
            "source_item_id",
            "attached_in_version",
            name="pk_canonical_opportunity_source_links",
        ),
    )
    op.create_index(
        "ix_opportunity_source_links_source_item",
        "canonical_opportunity_source_links",
        ["source_item_id", "opportunity_id"],
    )

    # Candidate observations point to the exact source/opportunity revisions
    # used by retrieval; an observation is never a decision or a merge.
    op.create_foreign_key(
        "fk_match_candidates_source_item_version",
        "match_candidates",
        "source_item_versions",
        ["source_item_id", "source_item_version"],
        ["source_item_id", "version"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_match_candidates_opportunity_version",
        "match_candidates",
        "canonical_opportunity_versions",
        ["opportunity_id", "opportunity_version"],
        ["opportunity_id", "version"],
        ondelete="RESTRICT",
    )

    for constraint_name, column_name in (
        ("fk_match_decisions_opportunity_a", "opportunity_a_id"),
        ("fk_match_decisions_opportunity_b", "opportunity_b_id"),
    ):
        op.create_foreign_key(
            constraint_name,
            "opportunity_match_decisions",
            "canonical_opportunities",
            [column_name],
            ["opportunity_id"],
            ondelete="RESTRICT",
        )

    for constraint_name, column_name in (
        ("fk_cannot_link_constraints_opportunity_a", "opportunity_a_id"),
        ("fk_cannot_link_constraints_opportunity_b", "opportunity_b_id"),
    ):
        op.create_foreign_key(
            constraint_name,
            "cannot_link_constraints",
            "canonical_opportunities",
            [column_name],
            ["opportunity_id"],
            ondelete="RESTRICT",
        )


def downgrade() -> None:
    op.drop_constraint(
        "fk_cannot_link_constraints_opportunity_b",
        "cannot_link_constraints",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_cannot_link_constraints_opportunity_a",
        "cannot_link_constraints",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_match_decisions_opportunity_b",
        "opportunity_match_decisions",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_match_decisions_opportunity_a",
        "opportunity_match_decisions",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_match_candidates_opportunity_version",
        "match_candidates",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_match_candidates_source_item_version",
        "match_candidates",
        type_="foreignkey",
    )

    op.drop_index(
        "ix_opportunity_source_links_source_item",
        table_name="canonical_opportunity_source_links",
    )
    op.drop_table("canonical_opportunity_source_links")

    op.drop_constraint(
        "fk_canonical_opportunities_current_version",
        "canonical_opportunities",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_canonical_opportunity_versions_status_updated",
        table_name="canonical_opportunity_versions",
    )
    op.drop_table("canonical_opportunity_versions")
    op.drop_table("canonical_opportunities")

    op.drop_constraint(
        "fk_source_items_current_version",
        "source_items",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_source_item_versions_retrieved_at",
        table_name="source_item_versions",
    )
    op.drop_index(
        "ix_source_item_versions_fingerprint",
        table_name="source_item_versions",
    )
    op.drop_table("source_item_versions")
    op.drop_index(
        "uq_source_items_source_url_without_external_id",
        table_name="source_items",
    )
    op.drop_index(
        "uq_source_items_source_external_id",
        table_name="source_items",
    )
    op.drop_table("source_items")
