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


class OpportunityMatchResolutionCaseModel(Base):
    """Current lifecycle pointer for one exact, version-scoped identity question."""

    __tablename__ = "opportunity_match_resolution_cases"
    __table_args__ = (
        UniqueConstraint(
            "case_fingerprint",
            name="uq_match_resolution_cases_fingerprint",
        ),
        UniqueConstraint(
            "source_item_id",
            "source_item_version",
            "opportunity_id",
            "opportunity_version",
            name="uq_match_resolution_cases_candidate_pair",
        ),
        CheckConstraint(
            "length(case_fingerprint) = 64",
            name="ck_match_resolution_cases_fingerprint_length",
        ),
        CheckConstraint(
            "source_item_version >= 1 AND opportunity_version >= 1 AND revision >= 1",
            name="ck_match_resolution_cases_positive_versions",
        ),
        CheckConstraint(
            "updated_at >= opened_at AND (closed_at IS NULL OR closed_at >= updated_at)",
            name="ck_match_resolution_cases_monotonic_timestamps",
        ),
        CheckConstraint(
            "status IN ('waiting_for_evidence', 'ready_for_reevaluation', "
            "'reevaluation_deferred', 'resolved', 'superseded')",
            name="ck_match_resolution_cases_status",
        ),
        CheckConstraint(
            "trigger_reason IN ('internal_identity_conflict', "
            "'identity_evidence_unresolved', 'identity_evidence_missing')",
            name="ck_match_resolution_cases_trigger_reason",
        ),
        CheckConstraint(
            "(status = 'waiting_for_evidence' "
            "AND resume_condition = 'relevant_evidence_changed' "
            "AND closed_at IS NULL AND closure_rationale IS NULL) OR "
            "(status = 'ready_for_reevaluation' AND resume_condition IS NULL "
            "AND closed_at IS NULL AND closure_rationale IS NULL) OR "
            "(status IN ('resolved', 'superseded') "
            "AND resume_condition IS NULL AND closed_at IS NOT NULL "
            "AND closure_rationale IS NOT NULL AND length(btrim(closure_rationale)) > 0)",
            name="ck_match_resolution_cases_lifecycle",
        ),
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_match_resolution_cases_source_item_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["opportunity_id", "opportunity_version"],
            [
                "canonical_opportunity_versions.opportunity_id",
                "canonical_opportunity_versions.version",
            ],
            name="fk_match_resolution_cases_opportunity_version",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["current_evaluation_id"],
            ["opportunity_match_evaluations.evaluation_id"],
            name="fk_match_resolution_cases_current_evaluation",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_match_resolution_cases_waiting_acquisition_checked",
            "acquisition_checked_at",
            "updated_at",
            postgresql_where=text("status = 'waiting_for_evidence'"),
        ),
        Index(
            "ix_match_resolution_cases_source_pair",
            "source_item_id",
            "opportunity_id",
            "status",
        ),
    )

    case_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    case_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(Integer, nullable=False)
    opportunity_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    opportunity_version: Mapped[int] = mapped_column(Integer, nullable=False)
    current_evaluation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    trigger_reason: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    resume_condition: Mapped[str | None] = mapped_column(String(64), nullable=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    acquisition_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closure_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)


class OpportunityMatchResolutionCaseRevisionModel(Base):
    """Append-only audit event for each state/evidence change to a resolution case."""

    __tablename__ = "opportunity_match_resolution_case_revisions"
    __table_args__ = (
        UniqueConstraint(
            "case_id",
            "revision",
            name="uq_match_resolution_case_revisions_case_revision",
        ),
        CheckConstraint(
            "revision >= 1",
            name="ck_match_resolution_case_revisions_positive_revision",
        ),
        CheckConstraint(
            "event_type IN ('opened', 'evidence_refreshed', 'reopened', 'evidence_changed', "
            "'reevaluation_deferred', 'resolved', 'superseded')",
            name="ck_match_resolution_case_revisions_event_type",
        ),
        CheckConstraint(
            "status IN ('waiting_for_evidence', 'ready_for_reevaluation', "
            "'resolved', 'superseded')",
            name="ck_match_resolution_case_revisions_status",
        ),
        CheckConstraint(
            "trigger_reason IN ('internal_identity_conflict', "
            "'identity_evidence_unresolved', 'identity_evidence_missing')",
            name="ck_match_resolution_case_revisions_trigger_reason",
        ),
        CheckConstraint(
            "(status = 'waiting_for_evidence' AND resume_condition = 'relevant_evidence_changed' "
            "AND closure_rationale IS NULL) OR "
            "(status = 'ready_for_reevaluation' AND resume_condition IS NULL "
            "AND closure_rationale IS NULL) OR "
            "(status IN ('resolved', 'superseded') "
            "AND resume_condition IS NULL AND closure_rationale IS NOT NULL "
            "AND length(btrim(closure_rationale)) > 0)",
            name="ck_match_resolution_case_revisions_lifecycle",
        ),
        ForeignKeyConstraint(
            ["case_id"],
            ["opportunity_match_resolution_cases.case_id"],
            name="fk_match_resolution_case_revisions_case",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["evaluation_id"],
            ["opportunity_match_evaluations.evaluation_id"],
            name="fk_match_resolution_case_revisions_evaluation",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_match_resolution_case_revisions_evaluation",
            "evaluation_id",
        ),
    )

    revision_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    case_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    evaluation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    trigger_reason: Mapped[str] = mapped_column(String(64), nullable=False)
    resume_condition: Mapped[str | None] = mapped_column(String(64), nullable=True)
    closure_rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MatchResolutionAcquisitionAttemptModel(Base):
    """Durable audit record for one governed attempt to acquire matching evidence."""

    __tablename__ = "match_resolution_acquisition_attempts"
    __table_args__ = (
        UniqueConstraint(
            "case_id",
            "source_id",
            "attempt_number",
            name="uq_match_resolution_acquisition_case_source_attempt",
        ),
        CheckConstraint(
            "case_revision >= 1 AND attempt_number >= 1 AND result_count >= 0",
            name="ck_match_resolution_acquisition_positive_counters",
        ),
        CheckConstraint(
            "length(keyword_fingerprint) = 64 AND length(btrim(connector_id)) > 0",
            name="ck_match_resolution_acquisition_identity",
        ),
        CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at",
            name="ck_match_resolution_acquisition_timestamps",
        ),
        CheckConstraint(
            "retry_at IS NULL OR (outcome = 'transient_failure' AND completed_at IS NOT NULL "
            "AND retry_at > completed_at)",
            name="ck_match_resolution_acquisition_retry_time",
        ),
        CheckConstraint(
            "(outcome IS NULL AND completed_at IS NULL AND error_code IS NULL) OR "
            "(outcome = 'completed' AND completed_at IS NOT NULL AND result_count > 0 "
            "AND error_code IS NULL AND retry_at IS NULL) OR "
            "(outcome = 'no_results' AND completed_at IS NOT NULL AND result_count = 0 "
            "AND error_code IS NULL AND retry_at IS NULL) OR "
            "(outcome IN ('denied', 'transient_failure', 'permanent_failure') "
            "AND completed_at IS NOT NULL AND result_count = 0 "
            "AND error_code IS NOT NULL AND length(btrim(error_code)) > 0)",
            name="ck_match_resolution_acquisition_outcome",
        ),
        ForeignKeyConstraint(
            ["case_id"],
            ["opportunity_match_resolution_cases.case_id"],
            name="fk_match_resolution_acquisition_case",
            ondelete="RESTRICT",
        ),
        Index(
            "ix_match_resolution_acquisition_case_source_started",
            "case_id",
            "source_id",
            "started_at",
        ),
        Index(
            "ix_match_resolution_acquisition_source_started",
            "source_id",
            "started_at",
        ),
    )

    attempt_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    case_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    case_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    source_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    connector_id: Mapped[str] = mapped_column(String(128), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    keyword_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)
    result_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_code: Mapped[str | None] = mapped_column(String(128), nullable=True)


class MatchResolutionEvidenceChangeModel(Base):
    """Transactional outbox entry for one newly persisted assertion batch."""

    __tablename__ = "match_resolution_evidence_changes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_item_id", "source_item_version"],
            ["source_item_versions.source_item_id", "source_item_versions.version"],
            name="fk_match_resolution_evidence_changes_source_version",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "source_item_version >= 1",
            name="ck_match_resolution_evidence_changes_positive_version",
        ),
        CheckConstraint(
            "length(btrim(analyzer_version)) > 0 "
            "AND length(btrim(prompt_version)) > 0 "
            "AND length(btrim(schema_version)) > 0",
            name="ck_match_resolution_evidence_changes_versions_nonblank",
        ),
        CheckConstraint(
            "processed_at IS NULL OR processed_at >= occurred_at",
            name="ck_match_resolution_evidence_changes_monotonic_timestamps",
        ),
        UniqueConstraint(
            "source_item_id",
            "source_item_version",
            "analyzer_version",
            "prompt_version",
            "schema_version",
            name="uq_match_resolution_evidence_changes_batch",
        ),
        Index(
            "ix_match_resolution_evidence_changes_pending",
            "occurred_at",
            "event_id",
            postgresql_where=text("processed_at IS NULL"),
        ),
    )

    event_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    source_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_item_version: Mapped[int] = mapped_column(Integer, nullable=False)
    analyzer_version: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(128), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(128), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
