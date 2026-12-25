"""Tests for immutable, idempotent evidence evaluation records."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from opportunity_agent.domain.matching import (
    CandidateRetrievalMethod,
    MatchBasis,
    MatchCandidate,
    MatchCriterion,
    MatchOutcome,
    OpportunityMatchEvaluation,
    OpportunityMatchEvaluationStatus,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 25, 20, 0, tzinfo=UTC)


def make_candidate(**overrides: object) -> MatchCandidate:
    values: dict[str, object] = {
        "source_item_id": new_entity_id(),
        "source_item_version": 4,
        "opportunity_id": new_entity_id(),
        "opportunity_version": OpportunityVersion(3),
        "retrieval_methods": frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        "retrieval_version": "canonical-title-trigram-v1",
        "retrieved_at": NOW,
        "retrieval_score": Decimal("0.87"),
    }
    values.update(overrides)
    return MatchCandidate(**values)  # type: ignore[arg-type]


def make_basis(
    criterion: MatchCriterion = MatchCriterion.UNRESOLVED_IDENTITY,
) -> tuple[MatchBasis, ...]:
    return (
        MatchBasis(
            criterion=criterion,
            assertion_ids=(new_entity_id(),),
            explanation="Explicit, version-bound assertion evidence.",
        ),
    )


def make_evaluation(**overrides: object) -> OpportunityMatchEvaluation:
    values: dict[str, object] = {
        "evaluation_id": new_entity_id(),
        "candidate": make_candidate(),
        "status": OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        "suggested_outcome": MatchOutcome.UNCERTAIN_MATCH,
        "basis": make_basis(),
        "rationale": "The snapshot contains contradictory explicit identifiers.",
        "compared_source_item_count": 2,
        "evaluated_at": NOW,
    }
    values.update(overrides)
    return OpportunityMatchEvaluation(**values)  # type: ignore[arg-type]


def test_evaluation_fingerprint_is_stable_across_retry_identifiers_and_timestamps() -> None:
    first = make_evaluation()
    retried = make_evaluation(
        evaluation_id=new_entity_id(),
        candidate=first.candidate,
        basis=first.basis,
        evaluated_at=NOW + timedelta(minutes=2),
    )

    assert first.fingerprint == retried.fingerprint


def test_evaluation_fingerprint_changes_when_evidence_or_candidate_versions_change() -> None:
    original = make_evaluation()
    changed_basis = make_basis()
    changed_evidence = make_evaluation(basis=changed_basis)
    changed_candidate = make_evaluation(
        candidate=make_candidate(
            source_item_id=original.candidate.source_item_id,
            source_item_version=original.candidate.source_item_version + 1,
            opportunity_id=original.candidate.opportunity_id,
            opportunity_version=original.candidate.opportunity_version,
        )
    )

    assert original.fingerprint != changed_evidence.fingerprint
    assert original.fingerprint != changed_candidate.fingerprint


@pytest.mark.parametrize(
    ("status", "outcome", "basis"),
    [
        (
            OpportunityMatchEvaluationStatus.DECISIVE_SAME,
            MatchOutcome.SAME_OPPORTUNITY,
            make_basis(MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER),
        ),
        (
            OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            make_basis(MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS),
        ),
        (
            OpportunityMatchEvaluationStatus.UNCERTAIN,
            MatchOutcome.UNCERTAIN_MATCH,
            make_basis(),
        ),
        (
            OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
            MatchOutcome.UNCERTAIN_MATCH,
            make_basis(),
        ),
    ],
)
def test_evaluation_accepts_consistent_suggestions(status, outcome, basis) -> None:
    evaluation = make_evaluation(status=status, suggested_outcome=outcome, basis=basis)

    assert evaluation.status is status
    assert evaluation.suggested_outcome is outcome


@pytest.mark.parametrize(
    ("status", "outcome", "basis"),
    [
        (
            OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
            MatchOutcome.DISTINCT_OPPORTUNITY,
            make_basis(MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS),
        ),
        (
            OpportunityMatchEvaluationStatus.UNCERTAIN,
            MatchOutcome.UNCERTAIN_MATCH,
            make_basis(MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER),
        ),
        (
            OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE,
            None,
            make_basis(),
        ),
        (
            OpportunityMatchEvaluationStatus.STALE_CANDIDATE,
            MatchOutcome.UNCERTAIN_MATCH,
            (),
        ),
    ],
)
def test_evaluation_rejects_inconsistent_status_outcome_or_basis(status, outcome, basis) -> None:
    with pytest.raises(InvalidValueObject):
        make_evaluation(status=status, suggested_outcome=outcome, basis=basis)


def test_evaluation_rejects_invalid_counts_timestamps_and_versions() -> None:
    with pytest.raises(InvalidValueObject, match="non-negative"):
        make_evaluation(compared_source_item_count=-1)
    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        make_evaluation(evaluated_at=datetime(2026, 12, 25, 20, 0))
    with pytest.raises(InvalidValueObject, match="1 to 128"):
        make_evaluation(evaluation_version=" " * 129)
