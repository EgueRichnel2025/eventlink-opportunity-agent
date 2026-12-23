"""Persist version-bound field assessments, extracted assertions, and evidence.

Revision ID: 0007_assertion_evidence_persistence
Revises: 0006_source_discovery_cursors
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_assertion_evidence_persistence"
down_revision: str | None = "0006_source_discovery_cursors"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source_field_assessments",
        sa.Column("source_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("analyzer_version", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.Column("schema_version", sa.Text(), nullable=False),
        sa.Column("field_path", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_item_version >= 1",
            name="ck_source_field_assessments_positive_source_version",
        ),
        sa.CheckConstraint(
            "status IN ('explicit', 'inferred', 'missing', 'conflicting')",
            name="ck_source_field_assessments_status",
        ),
        sa.CheckConstraint(
            "field_path ~ '^[a-z][a-z0-9_]*(\\.[a-z][a-z0-9_]*)*$'",
            name="ck_source_field_assessments_field_path",
        ),
        sa.CheckConstraint(
            "status <> 'missing' OR (reason IS NOT NULL AND length(btrim(reason)) > 0)",
            name="ck_source_field_assessments_missing_reason",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_field_assessments_source_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "source_item_id",
            "source_item_version",
            "analyzer_version",
            "prompt_version",
            "schema_version",
            "field_path",
            name="pk_source_field_assessments",
        ),
    )
    op.create_index(
        "ix_source_field_assessments_source_version",
        "source_field_assessments",
        ["source_item_id", "source_item_version"],
    )

    op.create_table(
        "extracted_assertions",
        sa.Column("assertion_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("analyzer_version", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.Column("schema_version", sa.Text(), nullable=False),
        sa.Column("field_path", sa.Text(), nullable=False),
        sa.Column("value_type", sa.Text(), nullable=False),
        sa.Column("value_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Numeric(6, 5), nullable=False),
        sa.Column("inference_rule", sa.Text(), nullable=True),
        sa.Column("extracted_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_item_version >= 1",
            name="ck_extracted_assertions_positive_source_version",
        ),
        sa.CheckConstraint(
            "status IN ('explicit', 'inferred')",
            name="ck_extracted_assertions_status",
        ),
        sa.CheckConstraint(
            "value_type IN ('str', 'int', 'decimal', 'bool', 'date', 'datetime', 'tuple_str')",
            name="ck_extracted_assertions_value_type",
        ),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_extracted_assertions_confidence",
        ),
        sa.CheckConstraint(
            "(status = 'explicit' AND inference_rule IS NULL) OR "
            "(status = 'inferred' AND inference_rule IS NOT NULL "
            "AND length(btrim(inference_rule)) > 0)",
            name="ck_extracted_assertions_inference_rule",
        ),
        sa.ForeignKeyConstraint(
            [
                "source_item_id",
                "source_item_version",
                "analyzer_version",
                "prompt_version",
                "schema_version",
                "field_path",
            ],
            [
                "source_field_assessments.source_item_id",
                "source_field_assessments.source_item_version",
                "source_field_assessments.analyzer_version",
                "source_field_assessments.prompt_version",
                "source_field_assessments.schema_version",
                "source_field_assessments.field_path",
            ],
            name="fk_extracted_assertions_field_assessment",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("assertion_id", name="pk_extracted_assertions"),
        sa.UniqueConstraint(
            "assertion_id",
            "source_item_id",
            "source_item_version",
            name="uq_extracted_assertions_id_source_version",
        ),
    )
    op.create_index(
        "ix_extracted_assertions_source_field",
        "extracted_assertions",
        ["source_item_id", "source_item_version", "field_path"],
    )

    op.create_table(
        "source_evidence",
        sa.Column("evidence_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.Column("locator_kind", sa.Text(), nullable=False),
        sa.Column("locator", sa.Text(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=True),
        sa.Column("observed_value", sa.Text(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_item_version >= 1",
            name="ck_source_evidence_positive_source_version",
        ),
        sa.CheckConstraint(
            "locator_kind IN ('text_quote', 'dom_selector', 'json_pointer', "
            "'document_page', 'url_fragment', 'structured_field')",
            name="ck_source_evidence_locator_kind",
        ),
        sa.CheckConstraint(
            "length(btrim(locator)) > 0 AND length(btrim(observed_value)) > 0",
            name="ck_source_evidence_nonblank_observation",
        ),
        sa.CheckConstraint(
            "locator_kind <> 'text_quote' OR (quote IS NOT NULL AND length(btrim(quote)) > 0)",
            name="ck_source_evidence_text_quote",
        ),
        sa.ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_evidence_source_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("evidence_id", name="pk_source_evidence"),
        sa.UniqueConstraint(
            "evidence_id",
            "source_item_id",
            "source_item_version",
            name="uq_source_evidence_id_source_version",
        ),
    )
    op.create_index(
        "ix_source_evidence_source_version",
        "source_evidence",
        ["source_item_id", "source_item_version"],
    )

    op.create_table(
        "extracted_assertion_evidence",
        sa.Column("assertion_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("evidence_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_item_version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["assertion_id", "source_item_id", "source_item_version"],
            [
                "extracted_assertions.assertion_id",
                "extracted_assertions.source_item_id",
                "extracted_assertions.source_item_version",
            ],
            name="fk_assertion_evidence_assertion_version",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["evidence_id", "source_item_id", "source_item_version"],
            [
                "source_evidence.evidence_id",
                "source_evidence.source_item_id",
                "source_evidence.source_item_version",
            ],
            name="fk_assertion_evidence_evidence_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "assertion_id", "evidence_id", name="pk_extracted_assertion_evidence"
        ),
    )


def downgrade() -> None:
    op.drop_table("extracted_assertion_evidence")
    op.drop_index("ix_source_evidence_source_version", table_name="source_evidence")
    op.drop_table("source_evidence")
    op.drop_index("ix_extracted_assertions_source_field", table_name="extracted_assertions")
    op.drop_table("extracted_assertions")
    op.drop_index(
        "ix_source_field_assessments_source_version",
        table_name="source_field_assessments",
    )
    op.drop_table("source_field_assessments")
