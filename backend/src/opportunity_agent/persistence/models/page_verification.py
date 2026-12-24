"""PostgreSQL mappings for append-only opportunity page inspections and human decisions."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class OpportunityPageVerificationModel(Base):
    """One immutable automated inspection outcome for one opportunity version."""

    __tablename__ = "opportunity_page_verifications"
    __table_args__ = (
        CheckConstraint(
            "opportunity_version >= 1",
            name="ck_opportunity_page_verifications_positive_opportunity_version",
        ),
        CheckConstraint(
            "status IN ('UNCONFIRMED', 'INACCESSIBLE', 'AMBIGUOUS', 'BLOCKED')",
            name="ck_opportunity_page_verifications_status",
        ),
        CheckConstraint(
            "length(btrim(status_reason)) > 0",
            name="ck_opportunity_page_verifications_reason_nonempty",
        ),
        CheckConstraint(
            "(page_source_item_id IS NULL AND page_source_item_version IS NULL) OR "
            "(page_source_item_id IS NOT NULL AND page_source_item_version IS NOT NULL "
            "AND page_source_item_version >= 1)",
            name="ck_opportunity_page_verifications_page_source_pair",
        ),
        CheckConstraint(
            "status <> 'UNCONFIRMED' OR "
            "(operator_source_id IS NOT NULL AND page_source_item_id IS NOT NULL)",
            name="ck_opportunity_page_verifications_success_has_evidence",
        ),
        CheckConstraint(
            "status <> 'AMBIGUOUS' OR operator_source_id IS NULL",
            name="ck_opportunity_page_verifications_ambiguous_no_operator",
        ),
        ForeignKeyConstraint(
            ["opportunity_id", "opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_opportunity_page_verifications_opportunity_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["page_source_item_id", "page_source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_opportunity_page_verifications_page_source_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["operator_source_id"],
            ["source_authorizations.source_id"],
            name="fk_opportunity_page_verifications_operator_source",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_opportunity_page_verifications_opportunity_observed",
            "opportunity_id",
            "opportunity_version",
            "observed_at",
        ),
        Index(
            "ix_opportunity_page_verifications_page_source",
            "page_source_item_id",
            "page_source_item_version",
        ),
    )

    verification_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    opportunity_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    opportunity_version: Mapped[int] = mapped_column(Integer, nullable=False)
    requested_url: Mapped[str] = mapped_column(Text, nullable=False)
    destination_host: Mapped[str] = mapped_column(Text, nullable=False)
    operator_source_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    page_source_item_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    page_source_item_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    status_reason: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OpportunityPageReviewDecisionModel(Base):
    """Append-only human review decision, separate from the automated observation."""

    __tablename__ = "opportunity_page_review_decisions"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('CONFIRMED', 'REJECTED', 'NEEDS_MORE_EVIDENCE')",
            name="ck_opportunity_page_review_decisions_decision",
        ),
        CheckConstraint(
            "length(btrim(reviewer_reference)) > 0 AND length(btrim(rationale)) > 0",
            name="ck_opportunity_page_review_decisions_audit_nonempty",
        ),
        ForeignKeyConstraint(
            ["verification_id"],
            ["opportunity_page_verifications.verification_id"],
            name="fk_opportunity_page_review_decisions_verification",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_opportunity_page_review_decisions_verification_decided",
            "verification_id",
            "decided_at",
        ),
    )

    decision_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    verification_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    decision: Mapped[str] = mapped_column(Text, nullable=False)
    reviewer_reference: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
