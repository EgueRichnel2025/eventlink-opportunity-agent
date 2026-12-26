"""Tests for autonomous identity-resolution case lifecycle invariants."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from opportunity_agent.domain.matching import (
    CandidateRetrievalMethod,
    MatchBasis,
    MatchCandidate,
    MatchCriterion,
    MatchOutcome,
    MatchResolutionCaseStatus,
    MatchResolutionResumeCondition,
    MatchResolutionTriggerReason,
    OpportunityMatchEvaluation,
    OpportunityMatchEvaluationStatus,
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 25, 22, 0, tzinfo=UTC)


def make_candidate(**overrides: object) -> MatchCandidate:
    values: dict[str, object] = {
        "source_item_id": new_entity_id(),
        "source_item_version": 2,
        "opportunity_id": new_entity_id(),
        "opportunity_version": OpportunityVersion(3),
        "retrieval_methods": frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        "retrieval_version": "retrieval-v1",
        "retrieved_at": NOW,
        "retrieval_score": Decimal("0.85"),
    }
    values.update(overrides)
    return MatchCandidate(**values)  # type: ignore[arg-type]


def make_evaluation(
    *,
    candidate: MatchCandidate | None = None,
    status: OpportunityMatchEvaluationStatus = OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
    at: datetime = NOW,
    version: str = "identity-evidence-v1",
) -> OpportunityMatchEvaluation:
    if status in {
        OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        OpportunityMatchEvaluationStatus.UNCERTAIN,
    }:
        outcome = MatchOutcome.UNCERTAIN_MATCH
        basis = (
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=(new_entity_id(), new_entity_id()),
                explanation="The candidate identity remains unresolved.",
            ),
        )
    elif status is OpportunityMatchEvaluationStatus.DECISIVE_SAME:
        outcome = MatchOutcome.SAME_OPPORTUNITY
        basis = (
            MatchBasis(
                criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
                assertion_ids=(new_entity_id(),),
                explanation="The official identity identifier is shared.",
            ),
        )
    elif status is OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT:
        outcome = MatchOutcome.DISTINCT_OPPORTUNITY
        basis = (
            MatchBasis(
                criterion=MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
                assertion_ids=(new_entity_id(),),
                explanation="The official identity identifiers differ.",
            ),
        )
    else:
        outcome = None
        basis = ()
    return OpportunityMatchEvaluation.create(
        candidate=candidate or make_candidate(),
        status=status,
        suggested_outcome=outcome,
        basis=basis,
        rationale=f"Evaluation status: {status.value}",
        compared_source_item_count=2,
        evaluated_at=at,
        evaluation_version=version,
    )


def test_open_case_captures_trigger_and_waits_for_relevant_evidence() -> None:
    evaluation = make_evaluation()
    case = OpportunityMatchResolutionCase.open(evaluation, at=NOW + timedelta(seconds=1))

    assert case.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
    assert case.trigger_reason is MatchResolutionTriggerReason.INTERNAL_IDENTITY_CONFLICT
    assert case.resume_condition is MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED
    assert case.revision == 1
    assert case.current_evaluation is evaluation
    assert case.case_fingerprint


@pytest.mark.parametrize(
    ("evaluation_status", "expected_reason"),
    [
        (
            OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
            MatchResolutionTriggerReason.INTERNAL_IDENTITY_CONFLICT,
        ),
        (
            OpportunityMatchEvaluationStatus.UNCERTAIN,
            MatchResolutionTriggerReason.IDENTITY_EVIDENCE_UNRESOLVED,
        ),
        (
            OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE,
            MatchResolutionTriggerReason.IDENTITY_EVIDENCE_MISSING,
        ),
    ],
)
def test_all_explicit_unresolved_evaluation_classes_open_cases(
    evaluation_status, expected_reason
) -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(status=evaluation_status),
        at=NOW + timedelta(seconds=1),
    )

    assert case.trigger_reason is expected_reason


def test_decisive_or_stale_evaluation_cannot_open_a_resolution_case() -> None:
    with pytest.raises(InvalidValueObject, match="Only unresolved identity"):
        OpportunityMatchResolutionCase.open(
            make_evaluation(status=OpportunityMatchEvaluationStatus.DECISIVE_SAME),
            at=NOW + timedelta(seconds=1),
        )


def test_refresh_updates_only_the_same_versioned_candidate_pair() -> None:
    candidate = make_candidate()
    initial = OpportunityMatchResolutionCase.open(
        make_evaluation(candidate=candidate),
        at=NOW + timedelta(seconds=1),
    )
    new_evaluation = make_evaluation(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.UNCERTAIN,
        at=NOW + timedelta(minutes=1),
        version="identity-evidence-v2",
    )

    refreshed = initial.refresh(new_evaluation, at=NOW + timedelta(minutes=2))

    assert refreshed.case_id == initial.case_id
    assert refreshed.revision == 2
    assert refreshed.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
    assert refreshed.trigger_reason is MatchResolutionTriggerReason.IDENTITY_EVIDENCE_UNRESOLVED
    assert refreshed.current_evaluation is new_evaluation


def test_refresh_is_idempotent_for_the_same_evidence_fingerprint() -> None:
    evaluation = make_evaluation()
    case = OpportunityMatchResolutionCase.open(evaluation, at=NOW + timedelta(seconds=1))

    refreshed = case.refresh(evaluation, at=NOW + timedelta(minutes=1))

    assert refreshed is case
    assert refreshed.revision == 1


def test_refresh_rejects_an_older_evaluation_even_when_replayed_later() -> None:
    candidate = make_candidate()
    current = make_evaluation(candidate=candidate)
    case = OpportunityMatchResolutionCase.open(current, at=NOW + timedelta(seconds=1))
    older = make_evaluation(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.UNCERTAIN,
        at=NOW - timedelta(minutes=1),
        version="identity-evidence-old",
    )

    with pytest.raises(InvalidValueObject, match="cannot regress"):
        case.refresh(older, at=NOW + timedelta(minutes=2))


def test_case_rejects_a_different_candidate_pair() -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(),
        at=NOW + timedelta(seconds=1),
    )
    replacement = make_evaluation(
        candidate=make_candidate(),
        at=NOW + timedelta(minutes=1),
    )

    with pytest.raises(InvariantViolation, match="different candidate snapshot pair"):
        case.refresh(replacement, at=NOW + timedelta(minutes=2))


@pytest.mark.parametrize(
    "status",
    [
        OpportunityMatchEvaluationStatus.DECISIVE_SAME,
        OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT,
    ],
)
def test_case_resolves_only_from_a_decisive_evaluation(status) -> None:
    candidate = make_candidate()
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(candidate=candidate),
        at=NOW + timedelta(seconds=1),
    )
    decisive = make_evaluation(
        candidate=candidate,
        status=status,
        at=NOW + timedelta(minutes=1),
    )

    resolved = case.resolve(
        decisive,
        at=NOW + timedelta(minutes=2),
        rationale="New source-backed identity evidence resolves the candidate pair.",
    )

    assert resolved.status is MatchResolutionCaseStatus.RESOLVED
    assert resolved.closed_at == NOW + timedelta(minutes=2)
    assert resolved.resume_condition is None
    assert resolved.revision == 2


def test_case_cannot_be_resolved_by_an_older_decisive_evaluation() -> None:
    candidate = make_candidate()
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(candidate=candidate),
        at=NOW + timedelta(seconds=1),
    )
    older = make_evaluation(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.DECISIVE_SAME,
        at=NOW - timedelta(minutes=1),
    )

    with pytest.raises(InvalidValueObject, match="older evidence evaluation"):
        case.resolve(
            older,
            at=NOW + timedelta(minutes=2),
            rationale="A delayed message must not close a newer case.",
        )


def test_case_can_be_superseded_only_by_a_stale_candidate_evaluation() -> None:
    candidate = make_candidate()
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(candidate=candidate),
        at=NOW + timedelta(seconds=1),
    )
    stale = make_evaluation(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.STALE_CANDIDATE,
        at=NOW + timedelta(minutes=1),
    )

    superseded = case.supersede(
        stale,
        at=NOW + timedelta(minutes=2),
        rationale="The candidate no longer references current canonical snapshots.",
    )

    assert superseded.status is MatchResolutionCaseStatus.SUPERSEDED
    assert superseded.closed_at == NOW + timedelta(minutes=2)


def test_case_key_coalesces_retrieval_retries_for_same_snapshots() -> None:
    first_candidate = make_candidate()
    second_candidate = make_candidate(
        source_item_id=first_candidate.source_item_id,
        source_item_version=first_candidate.source_item_version,
        opportunity_id=first_candidate.opportunity_id,
        opportunity_version=first_candidate.opportunity_version,
        retrieval_methods=frozenset({CandidateRetrievalMethod.FULL_TEXT_SEARCH}),
        retrieval_version="retrieval-v2",
        retrieval_score=None,
    )
    first = OpportunityMatchResolutionCase.open(
        make_evaluation(candidate=first_candidate),
        at=NOW + timedelta(seconds=1),
    )
    second = OpportunityMatchResolutionCase.open(
        make_evaluation(candidate=second_candidate),
        at=NOW + timedelta(seconds=1),
    )

    assert first.case_fingerprint == second.case_fingerprint
    assert first.candidate_key == second.candidate_key


def test_closed_case_requires_closure_rationale_and_timestamp() -> None:
    evaluation = make_evaluation()
    with pytest.raises(InvalidValueObject, match="closure timestamp"):
        OpportunityMatchResolutionCase(
            case_id=new_entity_id(),
            current_evaluation=make_evaluation(
                status=OpportunityMatchEvaluationStatus.DECISIVE_SAME
            ),
            trigger_reason=MatchResolutionTriggerReason.INTERNAL_IDENTITY_CONFLICT,
            status=MatchResolutionCaseStatus.RESOLVED,
            revision=2,
            opened_at=NOW,
            updated_at=NOW + timedelta(minutes=1),
            resume_condition=None,
        )
    with pytest.raises(InvalidValueObject, match="cannot predate"):
        OpportunityMatchResolutionCase.open(evaluation, at=NOW - timedelta(minutes=1))


def test_newer_relevant_evidence_wakes_case_for_reevaluation() -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(),
        at=NOW + timedelta(seconds=1),
    )

    ready = case.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=1),
        at=NOW + timedelta(minutes=2),
    )

    assert ready.status is MatchResolutionCaseStatus.READY_FOR_REEVALUATION
    assert ready.revision == 2
    assert ready.updated_at == NOW + timedelta(minutes=2)
    assert ready.resume_condition is None
    assert ready.closed_at is None
    assert ready.closure_rationale is None
    assert ready.current_evaluation is case.current_evaluation


def test_evidence_older_than_evaluation_does_not_wake_case() -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(),
        at=NOW + timedelta(seconds=1),
    )

    unchanged = case.wake_for_relevant_evidence(
        evidence_changed_at=NOW,
        at=NOW + timedelta(minutes=2),
    )

    assert unchanged is case


def test_new_evidence_during_ready_state_advances_case_revision() -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(),
        at=NOW + timedelta(seconds=1),
    )
    ready = case.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=1),
        at=NOW + timedelta(minutes=2),
    )

    duplicate = ready.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=3),
        at=NOW + timedelta(minutes=4),
    )

    assert duplicate is not ready
    assert duplicate.revision == 3
    assert duplicate.updated_at == NOW + timedelta(minutes=4)


def test_wakeup_rejects_future_evidence_and_stale_processing_timestamp() -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(),
        at=NOW + timedelta(seconds=1),
    )

    with pytest.raises(InvalidValueObject, match="future evidence"):
        case.wake_for_relevant_evidence(
            evidence_changed_at=NOW + timedelta(minutes=2),
            at=NOW + timedelta(minutes=1),
        )
    with pytest.raises(InvalidValueObject, match="timestamp is stale"):
        case.wake_for_relevant_evidence(
            evidence_changed_at=NOW + timedelta(minutes=1),
            at=NOW,
        )


def test_new_evidence_can_reopen_a_resolved_case_for_reevaluation() -> None:
    candidate = make_candidate()
    initial = OpportunityMatchResolutionCase.open(
        make_evaluation(candidate=candidate),
        at=NOW + timedelta(seconds=1),
    )
    decisive = make_evaluation(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.DECISIVE_SAME,
        at=NOW + timedelta(minutes=1),
    )
    resolved = initial.resolve(
        decisive,
        at=NOW + timedelta(minutes=2),
        rationale="The official identifier matched in the then-current snapshots.",
    )

    ready = resolved.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=3),
        at=NOW + timedelta(minutes=4),
    )

    assert ready.status is MatchResolutionCaseStatus.READY_FOR_REEVALUATION
    assert ready.revision == 3
    assert ready.closed_at is None
    assert ready.closure_rationale is None
    assert ready.current_evaluation is decisive


def test_newer_evidence_advances_an_already_ready_case_revision() -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(),
        at=NOW + timedelta(seconds=1),
    )
    first_ready = case.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=1),
        at=NOW + timedelta(minutes=2),
    )

    second_ready = first_ready.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=3),
        at=NOW + timedelta(minutes=4),
    )

    assert second_ready.status is MatchResolutionCaseStatus.READY_FOR_REEVALUATION
    assert second_ready.revision == 3
    assert second_ready.updated_at == NOW + timedelta(minutes=4)


def test_superseded_case_is_not_reopened_by_evidence_for_its_old_snapshot() -> None:
    candidate = make_candidate()
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(candidate=candidate),
        at=NOW + timedelta(seconds=1),
    )
    stale = make_evaluation(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.STALE_CANDIDATE,
        at=NOW + timedelta(minutes=1),
    )
    superseded = case.supersede(
        stale,
        at=NOW + timedelta(minutes=2),
        rationale="The canonical candidate snapshots are no longer current.",
    )

    unchanged = superseded.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=3),
        at=NOW + timedelta(minutes=4),
    )

    assert unchanged is superseded


def test_re_evaluating_unchanged_unresolved_evidence_parks_ready_case_again() -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(),
        at=NOW + timedelta(seconds=1),
    )
    ready = case.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=1),
        at=NOW + timedelta(minutes=2),
    )

    parked = ready.refresh(
        case.current_evaluation,
        at=NOW + timedelta(minutes=3),
    )

    assert parked.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
    assert parked.revision == 3
    assert parked.resume_condition is MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED


def test_deferring_ready_case_keeps_status_and_evaluation_but_advances_fifo_revision() -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(),
        at=NOW + timedelta(seconds=1),
    )
    ready = case.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=1),
        at=NOW + timedelta(minutes=2),
    )

    deferred = ready.defer_reevaluation(at=NOW + timedelta(minutes=3))

    assert deferred.status is MatchResolutionCaseStatus.READY_FOR_REEVALUATION
    assert deferred.current_evaluation is ready.current_evaluation
    assert deferred.revision == ready.revision + 1
    assert deferred.updated_at == NOW + timedelta(minutes=3)
    assert deferred.resume_condition is None
    assert deferred.closed_at is None


def test_deferring_non_ready_case_is_idempotent() -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(),
        at=NOW + timedelta(seconds=1),
    )

    assert case.defer_reevaluation(at=NOW + timedelta(minutes=2)) is case


def test_deferral_rejects_stale_timestamp() -> None:
    case = OpportunityMatchResolutionCase.open(
        make_evaluation(),
        at=NOW + timedelta(seconds=1),
    )
    ready = case.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=1),
        at=NOW + timedelta(minutes=2),
    )

    with pytest.raises(InvalidValueObject, match="deferral timestamp is stale"):
        ready.defer_reevaluation(at=NOW + timedelta(minutes=1))
