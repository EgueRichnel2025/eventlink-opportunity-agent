"""PostgreSQL mapping for immutable pre-canonical Source Item deduplication decisions."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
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


class SourceItemDeduplicationDecisionModel(Base):
    """Append-only identity resolution outcome before canonical projection."""

    __tablename__ = "source_item_deduplication_decisions"
    __table_args__ = (
        CheckConstraint(
            "source_item_version >= 1",
            name="ck_source_item_deduplication_positive_version",
        ),
        CheckConstraint(
            "outcome IN ('CREATE_NEW', 'LINK_TO_EXISTING', 'AMBIGUOUS', 'REVIEW_REQUIRED')",
            name="ck_source_item_deduplication_outcome",
        ),
        CheckConstraint(
            "evaluation_key ~ '^[a-f0-9]{64}$'",
            name="ck_source_item_deduplication_evaluation_key",
        ),
        CheckConstraint(
            "length(btrim(strategy_version)) > 0",
            name="ck_source_item_deduplication_strategy_nonblank",
        ),
        CheckConstraint(
            "(selected_opportunity_id IS NULL AND selected_opportunity_version IS NULL) OR "
            "(selected_opportunity_id IS NOT NULL AND selected_opportunity_version >= 1)",
            name="ck_source_item_deduplication_target_binding",
        ),
        CheckConstraint(
            "(outcome = 'LINK_TO_EXISTING' AND selected_opportunity_id IS NOT NULL) OR "
            "(outcome <> 'LINK_TO_EXISTING' AND selected_opportunity_id IS NULL)",
            name="ck_source_item_deduplication_link_target",
        ),
        CheckConstraint(
            "jsonb_typeof(candidates_json) = 'array' AND "
            "jsonb_typeof(reasons_json) = 'array' AND "
            "jsonb_typeof(basis_json) = 'array'",
            name="ck_source_item_deduplication_json_arrays",
        ),
        CheckConstraint(
            "outcome NOT IN ('AMBIGUOUS', 'REVIEW_REQUIRED') OR "
            "jsonb_array_length(reasons_json) > 0",
            name="ck_source_item_deduplication_nonterminal_reason",
        ),
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_source_item_deduplication_source_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["selected_opportunity_id", "selected_opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_source_item_deduplication_target_version",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "evaluation_key",
            name="uq_source_item_deduplication_evaluation_key",
        ),
        Index(
            "ix_source_item_deduplication_source_history",
            "source_item_id",
            "source_item_version",
            "evaluated_at",
        ),
        Index(
            "ix_source_item_deduplication_outcome_history",
            "outcome",
            "evaluated_at",
        ),
    )

    decision_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    evaluation_key: Mapped[str] = mapped_column(Text, nullable=False)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(Integer, nullable=False)
    validation_assessment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("source_item_validation_assessments.assessment_id", ondelete="RESTRICT"),
        nullable=False,
    )
    outcome: Mapped[str] = mapped_column(Text, nullable=False)
    selected_opportunity_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    selected_opportunity_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    candidates_json: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    basis_json: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    reasons_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    strategy_version: Mapped[str] = mapped_column(Text, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


__all__ = ["SourceItemDeduplicationDecisionModel"]
