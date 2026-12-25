"""PostgreSQL mappings for append-only match decisions and versioned constraints."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from opportunity_agent.persistence.models.base import Base


class MatchCandidateModel(Base):
    """One append-only retrieval observation for a version-scoped candidate pair."""

    __tablename__ = "match_candidates"
    __table_args__ = (
        CheckConstraint(
            "source_item_version >= 1",
            name="ck_match_candidates_positive_source_version",
        ),
        CheckConstraint(
            "opportunity_version >= 1",
            name="ck_match_candidates_positive_opportunity_version",
        ),
        CheckConstraint(
            "jsonb_typeof(retrieval_methods) = 'array' AND "
            "jsonb_array_length(retrieval_methods) > 0",
            name="ck_match_candidates_nonempty_retrieval_methods",
        ),
        CheckConstraint(
            "retrieval_score IS NULL OR (retrieval_score >= 0 AND retrieval_score <= 1)",
            name="ck_match_candidates_retrieval_score",
        ),
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_match_candidates_source_item_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["opportunity_id", "opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_match_candidates_opportunity_version",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_match_candidates_source_item_version",
            "source_item_id",
            "source_item_version",
            "retrieved_at",
        ),
        Index(
            "ix_match_candidates_opportunity_version",
            "opportunity_id",
            "opportunity_version",
            "retrieved_at",
        ),
    )

    candidate_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(Integer, nullable=False)
    opportunity_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    opportunity_version: Mapped[int] = mapped_column(Integer, nullable=False)
    retrieval_methods: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    retrieval_version: Mapped[str] = mapped_column(String(128), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    retrieval_score: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 18),
        nullable=True,
    )


class OpportunityMatchDecisionModel(Base):
    """Append-only audit row for a decision between two canonical opportunities."""

    __tablename__ = "opportunity_match_decisions"
    __table_args__ = (
        CheckConstraint(
            "opportunity_a_id <> opportunity_b_id",
            name="ck_match_decisions_distinct_pair",
        ),
        CheckConstraint(
            "opportunity_a_id < opportunity_b_id",
            name="ck_match_decisions_canonical_pair",
        ),
        CheckConstraint(
            "outcome IN ('same_opportunity', 'distinct_opportunity', "
            "'uncertain_match', 'cannot_link')",
            name="ck_match_decisions_outcome",
        ),
        CheckConstraint(
            "authority IN ('deterministic_policy', 'human_review')",
            name="ck_match_decisions_authority",
        ),
        CheckConstraint(
            "similarity_score IS NULL OR (similarity_score >= 0 AND similarity_score <= 1)",
            name="ck_match_decisions_similarity_score",
        ),
        ForeignKeyConstraint(
            ["opportunity_a_id"],
            ["canonical_opportunities.opportunity_id"],
            name="fk_match_decisions_opportunity_a",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["opportunity_b_id"],
            ["canonical_opportunities.opportunity_id"],
            name="fk_match_decisions_opportunity_b",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_match_decisions_pair_decided_at",
            "opportunity_a_id",
            "opportunity_b_id",
            "decided_at",
        ),
    )

    decision_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    opportunity_a_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    opportunity_b_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    basis: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    decided_by: Mapped[str] = mapped_column(Text, nullable=False)
    authority: Mapped[str] = mapped_column(String(32), nullable=False)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    similarity_score: Mapped[Decimal | None] = mapped_column(
        Numeric(20, 18),
        nullable=True,
    )


class CannotLinkConstraintModel(Base):
    """Current pointer/state for one stable unordered opportunity pair."""

    __tablename__ = "cannot_link_constraints"
    __table_args__ = (
        CheckConstraint(
            "opportunity_a_id <> opportunity_b_id",
            name="ck_cannot_link_constraints_distinct_pair",
        ),
        CheckConstraint(
            "opportunity_a_id < opportunity_b_id",
            name="ck_cannot_link_constraints_canonical_pair",
        ),
        CheckConstraint(
            "current_version >= 1",
            name="ck_cannot_link_constraints_positive_version",
        ),
        CheckConstraint(
            "current_status IN ('active', 'released')",
            name="ck_cannot_link_constraints_status",
        ),
        ForeignKeyConstraint(
            ["opportunity_a_id"],
            ["canonical_opportunities.opportunity_id"],
            name="fk_cannot_link_constraints_opportunity_a",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["opportunity_b_id"],
            ["canonical_opportunities.opportunity_id"],
            name="fk_cannot_link_constraints_opportunity_b",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["constraint_id", "current_version", "current_status"],
            [
                "cannot_link_constraint_revisions.constraint_id",
                "cannot_link_constraint_revisions.version",
                "cannot_link_constraint_revisions.status",
            ],
            name="fk_cannot_link_constraints_current_revision",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        Index(
            "uq_cannot_link_constraints_active_pair",
            "opportunity_a_id",
            "opportunity_b_id",
            unique=True,
            postgresql_where=text("current_status = 'active'"),
        ),
        Index(
            "ix_cannot_link_constraints_pair",
            "opportunity_a_id",
            "opportunity_b_id",
        ),
    )

    constraint_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    opportunity_a_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    opportunity_b_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False)
    current_status: Mapped[str] = mapped_column(String(16), nullable=False)


class CannotLinkConstraintRevisionModel(Base):
    """Immutable audit revision belonging to a stable cannot-link constraint."""

    __tablename__ = "cannot_link_constraint_revisions"
    __table_args__ = (
        UniqueConstraint(
            "constraint_id",
            "version",
            name="uq_cannot_link_revisions_constraint_version",
        ),
        UniqueConstraint(
            "constraint_id",
            "version",
            "status",
            name="uq_cannot_link_revisions_constraint_version_status",
        ),
        UniqueConstraint(
            "constraint_id",
            "revision_id",
            name="uq_cannot_link_revisions_constraint_revision",
        ),
        ForeignKeyConstraint(
            ["constraint_id", "previous_revision_id"],
            [
                "cannot_link_constraint_revisions.constraint_id",
                "cannot_link_constraint_revisions.revision_id",
            ],
            name="fk_cannot_link_revisions_previous",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "version >= 1",
            name="ck_cannot_link_revisions_positive_version",
        ),
        CheckConstraint(
            "status IN ('active', 'released')",
            name="ck_cannot_link_revisions_status",
        ),
        CheckConstraint(
            "(version = 1 AND previous_revision_id IS NULL) OR "
            "(version > 1 AND previous_revision_id IS NOT NULL)",
            name="ck_cannot_link_revisions_predecessor",
        ),
        Index(
            "ix_cannot_link_revisions_source_decision",
            "source_decision_id",
        ),
    )

    revision_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    constraint_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("cannot_link_constraints.constraint_id", ondelete="RESTRICT"),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    source_decision_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("opportunity_match_decisions.decision_id", ondelete="RESTRICT"),
        nullable=False,
    )
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    previous_revision_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )


class OpportunityMatchEvaluationModel(Base):
    """Append-only evidence evaluation for an exact versioned candidate pair."""

    __tablename__ = "opportunity_match_evaluations"
    __table_args__ = (
        UniqueConstraint(
            "evaluation_fingerprint",
            name="uq_match_evaluations_fingerprint",
        ),
        CheckConstraint(
            "length(evaluation_fingerprint) = 64",
            name="ck_match_evaluations_fingerprint_length",
        ),
        CheckConstraint(
            "source_item_version >= 1 AND opportunity_version >= 1",
            name="ck_match_evaluations_positive_versions",
        ),
        CheckConstraint(
            "jsonb_typeof(retrieval_methods) = 'array' "
            "AND jsonb_array_length(retrieval_methods) > 0",
            name="ck_match_evaluations_retrieval_methods",
        ),
        CheckConstraint(
            "retrieval_score IS NULL OR (retrieval_score >= 0 AND retrieval_score <= 1)",
            name="ck_match_evaluations_retrieval_score",
        ),
        CheckConstraint(
            "status IN ('decisive_same', 'decisive_distinct', 'internal_conflict', "
            "'uncertain', 'insufficient_evidence', 'stale_candidate')",
            name="ck_match_evaluations_status",
        ),
        CheckConstraint(
            "suggested_outcome IS NULL OR suggested_outcome IN "
            "('same_opportunity', 'distinct_opportunity', 'uncertain_match')",
            name="ck_match_evaluations_suggested_outcome",
        ),
        CheckConstraint(
            "(status = 'decisive_same' AND suggested_outcome = 'same_opportunity') OR "
            "(status = 'decisive_distinct' AND suggested_outcome = 'distinct_opportunity') OR "
            "(status IN ('internal_conflict', 'uncertain') "
            "AND suggested_outcome = 'uncertain_match') OR "
            "(status IN ('insufficient_evidence', 'stale_candidate') "
            "AND suggested_outcome IS NULL)",
            name="ck_match_evaluations_status_outcome",
        ),
        CheckConstraint(
            "jsonb_typeof(basis) = 'array' AND "
            "((suggested_outcome IS NULL AND jsonb_array_length(basis) = 0) OR "
            "(suggested_outcome IS NOT NULL AND jsonb_array_length(basis) > 0))",
            name="ck_match_evaluations_basis_consistency",
        ),
        CheckConstraint(
            "compared_source_item_count >= 0",
            name="ck_match_evaluations_nonnegative_source_count",
        ),
        CheckConstraint(
            "length(btrim(rationale)) > 0 AND length(btrim(evaluation_version)) > 0",
            name="ck_match_evaluations_audit_text",
        ),
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_match_evaluations_source_item_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["opportunity_id", "opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_match_evaluations_opportunity_version",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_match_evaluations_source_version_time",
            "source_item_id",
            "source_item_version",
            "evaluated_at",
        ),
        Index(
            "ix_match_evaluations_opportunity_version_time",
            "opportunity_id",
            "opportunity_version",
            "evaluated_at",
        ),
    )

    evaluation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    evaluation_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(Integer, nullable=False)
    opportunity_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    opportunity_version: Mapped[int] = mapped_column(Integer, nullable=False)
    retrieval_methods: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    retrieval_version: Mapped[str] = mapped_column(String(128), nullable=False)
    candidate_retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    retrieval_score: Mapped[Decimal | None] = mapped_column(Numeric(20, 18), nullable=True)
    evaluation_version: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    suggested_outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)
    basis: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    compared_source_item_count: Mapped[int] = mapped_column(Integer, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
