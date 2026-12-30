"""PostgreSQL mapping for append-only canonical opportunity validation assessments."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class OpportunityValidationAssessmentModel(Base):
    """One immutable evidence-validation result for an exact canonical version."""

    __tablename__ = "opportunity_validation_assessments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["opportunity_id", "opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_opportunity_validation_assessments_opportunity_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["validation_profile_id", "validation_profile_revision"],
            [
                "opportunity_validation_profile_revisions.profile_id",
                "opportunity_validation_profile_revisions.revision",
            ],
            name="fk_opp_validation_assessments_profile_revision",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "((validation_profile_id IS NULL AND validation_profile_revision IS NULL "
            "AND validation_profile_context_key IS NULL) OR "
            "(validation_profile_id IS NOT NULL AND validation_profile_revision IS NOT NULL "
            "AND validation_profile_revision >= 1 "
            "AND validation_profile_context_key IS NOT NULL "
            "AND length(btrim(validation_profile_context_key)) > 0))",
            name="ck_opp_validation_assessments_profile_binding",
        ),
        CheckConstraint(
            "opportunity_version >= 1",
            name="ck_opportunity_validation_assessments_positive_version",
        ),
        CheckConstraint(
            "status IN ('UNVERIFIED', 'PARTIALLY_VERIFIED', 'VERIFIED', "
            "'CONFLICTING', 'REVIEW_REQUIRED', 'INVALID')",
            name="ck_opportunity_validation_assessments_status",
        ),
        CheckConstraint(
            "length(btrim(rule_set_category)) > 0",
            name="ck_opportunity_validation_assessments_rule_set_category",
        ),
        CheckConstraint(
            "length(btrim(rule_set_version)) > 0",
            name="ck_opportunity_validation_assessments_rule_set_version",
        ),
        CheckConstraint(
            "length(btrim(policy_version)) > 0",
            name="ck_opportunity_validation_assessments_policy_version",
        ),
        CheckConstraint(
            "jsonb_typeof(fields_json) = 'array'",
            name="ck_opportunity_validation_assessments_fields_array",
        ),
        CheckConstraint(
            "jsonb_typeof(reasons_json) = 'array'",
            name="ck_opportunity_validation_assessments_reasons_array",
        ),
        Index(
            "ix_opportunity_validation_assessments_opportunity_history",
            "opportunity_id",
            "opportunity_version",
            "evaluated_at",
            "assessment_id",
        ),
        Index(
            "ix_opportunity_validation_assessments_status_evaluated",
            "status",
            "evaluated_at",
        ),
    )

    assessment_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    opportunity_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    opportunity_version: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    rule_set_category: Mapped[str] = mapped_column(Text, nullable=False)
    rule_set_version: Mapped[str] = mapped_column(Text, nullable=False)
    policy_version: Mapped[str] = mapped_column(Text, nullable=False)
    validation_profile_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    validation_profile_revision: Mapped[int | None] = mapped_column(nullable=True)
    validation_profile_context_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    fields_json: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    reasons_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)


__all__ = ["OpportunityValidationAssessmentModel"]
