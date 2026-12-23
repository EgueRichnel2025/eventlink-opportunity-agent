"""PostgreSQL mappings for source-versioned field assessments and evidence."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class SourceFieldAssessmentModel(Base):
    """One analyzer's outcome for one field on an exact source-item version."""

    __tablename__ = "source_field_assessments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_field_assessments_source_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "source_item_version >= 1",
            name="ck_source_field_assessments_positive_source_version",
        ),
        CheckConstraint(
            "status IN ('explicit', 'inferred', 'missing', 'conflicting')",
            name="ck_source_field_assessments_status",
        ),
        CheckConstraint(
            "field_path ~ '^[a-z][a-z0-9_]*(\\.[a-z][a-z0-9_]*)*$'",
            name="ck_source_field_assessments_field_path",
        ),
        CheckConstraint(
            "status <> 'missing' OR (reason IS NOT NULL AND length(btrim(reason)) > 0)",
            name="ck_source_field_assessments_missing_reason",
        ),
        Index(
            "ix_source_field_assessments_source_version",
            "source_item_id",
            "source_item_version",
        ),
    )

    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    source_item_version: Mapped[int] = mapped_column(primary_key=True)
    analyzer_version: Mapped[str] = mapped_column(Text, primary_key=True)
    prompt_version: Mapped[str] = mapped_column(Text, primary_key=True)
    schema_version: Mapped[str] = mapped_column(Text, primary_key=True)
    field_path: Mapped[str] = mapped_column(Text, primary_key=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ExtractedAssertionModel(Base):
    """One explicit or inferred value, tied to its field assessment and source version."""

    __tablename__ = "extracted_assertions"
    __table_args__ = (
        ForeignKeyConstraint(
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
        CheckConstraint(
            "source_item_version >= 1",
            name="ck_extracted_assertions_positive_source_version",
        ),
        CheckConstraint(
            "status IN ('explicit', 'inferred')",
            name="ck_extracted_assertions_status",
        ),
        CheckConstraint(
            "value_type IN ('str', 'int', 'decimal', 'bool', 'date', 'datetime', 'tuple_str')",
            name="ck_extracted_assertions_value_type",
        ),
        CheckConstraint(
            "confidence >= 0 AND confidence <= 1",
            name="ck_extracted_assertions_confidence",
        ),
        CheckConstraint(
            "(status = 'explicit' AND inference_rule IS NULL) OR "
            "(status = 'inferred' AND inference_rule IS NOT NULL "
            "AND length(btrim(inference_rule)) > 0)",
            name="ck_extracted_assertions_inference_rule",
        ),
        UniqueConstraint(
            "assertion_id",
            "source_item_id",
            "source_item_version",
            name="uq_extracted_assertions_id_source_version",
        ),
        Index(
            "ix_extracted_assertions_source_field",
            "source_item_id",
            "source_item_version",
            "field_path",
        ),
    )

    assertion_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(nullable=False)
    analyzer_version: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version: Mapped[str] = mapped_column(Text, nullable=False)
    schema_version: Mapped[str] = mapped_column(Text, nullable=False)
    field_path: Mapped[str] = mapped_column(Text, nullable=False)
    value_type: Mapped[str] = mapped_column(Text, nullable=False)
    value_json: Mapped[object] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[Decimal] = mapped_column(Numeric(20, 18), nullable=False)
    inference_rule: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SourceEvidenceModel(Base):
    """A localized observation from one immutable source-item version."""

    __tablename__ = "source_evidence"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_evidence_source_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "source_item_version >= 1",
            name="ck_source_evidence_positive_source_version",
        ),
        CheckConstraint(
            "locator_kind IN ('text_quote', 'dom_selector', 'json_pointer', "
            "'document_page', 'url_fragment', 'structured_field')",
            name="ck_source_evidence_locator_kind",
        ),
        CheckConstraint(
            "length(btrim(locator)) > 0 AND length(btrim(observed_value)) > 0",
            name="ck_source_evidence_nonblank_observation",
        ),
        CheckConstraint(
            "locator_kind <> 'text_quote' OR (quote IS NOT NULL AND length(btrim(quote)) > 0)",
            name="ck_source_evidence_text_quote",
        ),
        UniqueConstraint(
            "evidence_id",
            "source_item_id",
            "source_item_version",
            name="uq_source_evidence_id_source_version",
        ),
        Index(
            "ix_source_evidence_source_version",
            "source_item_id",
            "source_item_version",
        ),
    )

    evidence_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(nullable=False)
    locator_kind: Mapped[str] = mapped_column(Text, nullable=False)
    locator: Mapped[str] = mapped_column(Text, nullable=False)
    quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    observed_value: Mapped[str] = mapped_column(Text, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ExtractedAssertionEvidenceModel(Base):
    """Many-to-many link that enforces evidence from the assertion's same source version."""

    __tablename__ = "extracted_assertion_evidence"
    __table_args__ = (
        ForeignKeyConstraint(
            ["assertion_id", "source_item_id", "source_item_version"],
            [
                "extracted_assertions.assertion_id",
                "extracted_assertions.source_item_id",
                "extracted_assertions.source_item_version",
            ],
            name="fk_assertion_evidence_assertion_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["evidence_id", "source_item_id", "source_item_version"],
            [
                "source_evidence.evidence_id",
                "source_evidence.source_item_id",
                "source_evidence.source_item_version",
            ],
            name="fk_assertion_evidence_evidence_version",
            ondelete="RESTRICT",
        ),
    )

    assertion_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    evidence_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(nullable=False)


__all__ = [
    "ExtractedAssertionEvidenceModel",
    "ExtractedAssertionModel",
    "SourceEvidenceModel",
    "SourceFieldAssessmentModel",
]
