"""PostgreSQL mapping for per-Source-Item, pre-canonical validation assessments."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class SourceItemValidationAssessmentModel(Base):
    """Append-only validation result tied to one source version and exact profile revision."""

    __tablename__ = "source_item_validation_assessments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_item_validation_source_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["source_id", "source_authorization_version"],
            ["source_authorization_versions.source_id", "source_authorization_versions.version"],
            name="fk_source_item_validation_source_authorization_revision",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["validation_profile_id", "validation_profile_revision"],
            [
                "opportunity_validation_profile_revisions.profile_id",
                "opportunity_validation_profile_revisions.revision",
            ],
            name="fk_source_item_validation_profile_revision",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "source_item_version >= 1",
            name="ck_source_item_validation_positive_version",
        ),
        CheckConstraint(
            "candidate_category = lower(btrim(candidate_category)) "
            "AND candidate_category ~ '^[a-z][a-z0-9_]*$' "
            "AND context_key = lower(btrim(context_key)) "
            "AND context_key ~ '^[a-z][a-z0-9_-]*$'",
            name="ck_source_item_validation_category_context",
        ),
        CheckConstraint(
            "status IN ('ACCEPTED_FOR_DEDUPLICATION', 'NEEDS_REVIEW', "
            "'INSUFFICIENT_EVIDENCE', 'NO_APPROVED_PROFILE')",
            name="ck_source_item_validation_status",
        ),
        CheckConstraint(
            "((status = 'NO_APPROVED_PROFILE' AND validation_profile_id IS NULL "
            "AND validation_profile_revision IS NULL AND validation_profile_version IS NULL) "
            "OR (status <> 'NO_APPROVED_PROFILE' AND validation_profile_id IS NOT NULL "
            "AND validation_profile_revision IS NOT NULL AND validation_profile_revision >= 1 "
            "AND validation_profile_version IS NOT NULL "
            "AND length(btrim(validation_profile_version)) > 0))",
            name="ck_source_item_validation_profile_binding",
        ),
        CheckConstraint(
            "source_authorization_version IS NULL OR source_authorization_version >= 1",
            name="ck_source_item_validation_authorization_version",
        ),
        CheckConstraint(
            "evaluation_key ~ '^[a-f0-9]{64}$'",
            name="ck_source_item_validation_evaluation_key",
        ),
        CheckConstraint(
            "jsonb_typeof(fields_json) = 'array'",
            name="ck_source_item_validation_fields_array",
        ),
        CheckConstraint(
            "jsonb_typeof(reasons_json) = 'array'",
            name="ck_source_item_validation_reasons_array",
        ),
        CheckConstraint(
            "(status = 'NO_APPROVED_PROFILE' AND jsonb_array_length(fields_json) = 0 "
            "AND reasons_json ? 'no_approved_profile') OR "
            "(status <> 'NO_APPROVED_PROFILE' AND jsonb_array_length(fields_json) > 0)",
            name="ck_source_item_validation_no_profile_shape",
        ),
        CheckConstraint(
            "status <> 'ACCEPTED_FOR_DEDUPLICATION' OR reasons_json = '[]'::jsonb",
            name="ck_source_item_validation_accepted_reasons_empty",
        ),
        CheckConstraint(
            "status = 'ACCEPTED_FOR_DEDUPLICATION' OR jsonb_array_length(reasons_json) > 0",
            name="ck_source_item_validation_nonaccepted_reason_present",
        ),
        CheckConstraint(
            "length(btrim(policy_version)) > 0 "
            "AND length(btrim(analyzer_version)) > 0 "
            "AND length(btrim(prompt_version)) > 0 "
            "AND length(btrim(schema_version)) > 0",
            name="ck_source_item_validation_versions_nonblank",
        ),
        UniqueConstraint("evaluation_key", name="uq_source_item_validation_evaluation_key"),
        Index(
            "ix_source_item_validation_source_history",
            "source_item_id",
            "source_item_version",
            "evaluated_at",
        ),
        Index(
            "ix_source_item_validation_profile",
            "validation_profile_id",
            "validation_profile_revision",
        ),
        Index(
            "ix_source_item_validation_status",
            "status",
            "evaluated_at",
        ),
    )

    assessment_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    evaluation_key: Mapped[str] = mapped_column(Text, nullable=False)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(Integer, nullable=False)
    candidate_category: Mapped[str] = mapped_column(Text, nullable=False)
    context_key: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    policy_version: Mapped[str] = mapped_column(Text, nullable=False)
    analyzer_version: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_version: Mapped[str] = mapped_column(Text, nullable=False)
    schema_version: Mapped[str] = mapped_column(Text, nullable=False)
    source_authorization_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    validation_profile_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    validation_profile_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    validation_profile_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fields_json: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    reasons_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)


__all__ = ["SourceItemValidationAssessmentModel"]
