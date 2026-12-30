"""PostgreSQL mappings for the immutable validation-profile registry."""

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
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class OpportunityValidationProfileModel(Base):
    """Stable profile identity with a pointer to its latest lifecycle revision."""

    __tablename__ = "opportunity_validation_profiles"
    __table_args__ = (
        CheckConstraint(
            "current_revision >= 1",
            name="ck_opportunity_validation_profiles_positive_current_revision",
        ),
        CheckConstraint(
            "current_status IN ('DRAFT', 'IN_REVIEW', 'APPROVED', 'RETIRED')",
            name="ck_opportunity_validation_profiles_current_status",
        ),
        CheckConstraint(
            "category = lower(btrim(category)) AND category ~ '^[a-z][a-z0-9_]*$' "
            "AND length(btrim(profile_version)) > 0 "
            "AND context_key = lower(btrim(context_key)) "
            "AND context_key ~ '^[a-z][a-z0-9_-]*$'",
            name="ck_opportunity_validation_profiles_identity_fields",
        ),
        UniqueConstraint(
            "category",
            "context_key",
            "profile_version",
            name="uq_opportunity_validation_profiles_category_context_version",
        ),
        ForeignKeyConstraint(
            ["profile_id", "current_revision", "current_status"],
            [
                "opportunity_validation_profile_revisions.profile_id",
                "opportunity_validation_profile_revisions.revision",
                "opportunity_validation_profile_revisions.status",
            ],
            name="fk_opportunity_validation_profiles_current_revision",
            ondelete="RESTRICT",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        Index(
            "ix_opportunity_validation_profiles_category_context_status",
            "category",
            "context_key",
            "current_status",
        ),
        Index(
            "uq_opportunity_validation_profiles_approved_category_context",
            "category",
            "context_key",
            unique=True,
            postgresql_where=text("current_status = 'APPROVED'"),
        ),
    )

    profile_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    profile_version: Mapped[str] = mapped_column(Text, nullable=False)
    context_key: Mapped[str] = mapped_column(Text, nullable=False)
    current_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    current_status: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OpportunityValidationProfileRevisionModel(Base):
    """Immutable rule fields and audit evidence for one profile lifecycle revision."""

    __tablename__ = "opportunity_validation_profile_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["profile_id"],
            ["opportunity_validation_profiles.profile_id"],
            name="fk_opportunity_validation_profile_revisions_profile",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "profile_id",
            "revision",
            "status",
            name="uq_opportunity_validation_profile_revisions_revision_status",
        ),
        CheckConstraint(
            "revision >= 1",
            name="ck_opportunity_validation_profile_revisions_positive_revision",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'IN_REVIEW', 'APPROVED', 'RETIRED')",
            name="ck_opportunity_validation_profile_revisions_status",
        ),
        CheckConstraint(
            "jsonb_typeof(required_fields) = 'array' AND required_fields <> '[]'::jsonb",
            name="ck_opp_val_profile_revs_required_array",
        ),
        CheckConstraint(
            "jsonb_typeof(critical_fields) = 'array' AND critical_fields <@ required_fields",
            name="ck_opp_val_profile_revs_critical_array",
        ),
        CheckConstraint(
            "((status IN ('APPROVED', 'RETIRED')) AND reviewed_at IS NOT NULL) OR "
            "((status IN ('DRAFT', 'IN_REVIEW')) AND reviewed_at IS NULL)",
            name="ck_opp_val_profile_revs_review_evidence",
        ),
        CheckConstraint(
            "length(btrim(decided_by)) > 0 AND length(btrim(change_reason)) > 0",
            name="ck_opp_val_profile_revs_audit_evidence",
        ),
        Index(
            "ix_opp_val_profile_revs_history",
            "profile_id",
            "revision",
        ),
    )

    profile_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    required_fields: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    critical_fields: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_by: Mapped[str] = mapped_column(Text, nullable=False)
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


__all__ = [
    "OpportunityValidationProfileModel",
    "OpportunityValidationProfileRevisionModel",
]
