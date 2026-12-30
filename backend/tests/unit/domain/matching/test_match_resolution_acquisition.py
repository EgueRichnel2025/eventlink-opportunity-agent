"""Tests for bounded acquisition budgets and immutable attempt outcomes."""

from datetime import UTC, datetime, timedelta

import pytest

from opportunity_agent.domain.matching import (
    MatchResolutionAcquisitionAttempt,
    MatchResolutionAcquisitionBudget,
    MatchResolutionAcquisitionOutcome,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 26, 8, 0, tzinfo=UTC)


def make_attempt(**overrides: object) -> MatchResolutionAcquisitionAttempt:
    values: dict[str, object] = {
        "case_id": new_entity_id(),
        "case_revision": 2,
        "source_id": new_entity_id(),
        "connector_id": "grants-gov-api-v1",
        "attempt_number": 1,
        "keyword_fingerprint": "a" * 64,
        "at": NOW,
    }
    values.update(overrides)
    return MatchResolutionAcquisitionAttempt.start(**values)  # type: ignore[arg-type]


def test_attempt_records_exact_case_revision_source_and_query_digest() -> None:
    attempt = make_attempt()

    assert attempt.case_revision == 2
    assert attempt.attempt_number == 1
    assert attempt.connector_id == "grants-gov-api-v1"
    assert attempt.keyword_fingerprint == "a" * 64
    assert attempt.completed_at is None
    assert attempt.outcome is None
    assert not attempt.is_finished


def test_attempt_finish_is_immutable_and_requires_one_terminal_result() -> None:
    attempt = make_attempt()
    completed = attempt.finish(
        outcome=MatchResolutionAcquisitionOutcome.COMPLETED,
        at=NOW + timedelta(seconds=2),
        result_count=3,
    )

    assert attempt.completed_at is None
    assert completed.outcome is MatchResolutionAcquisitionOutcome.COMPLETED
    assert completed.result_count == 3
    assert completed.is_finished
    with pytest.raises(InvalidValueObject, match="cannot be changed"):
        completed.finish(
            outcome=MatchResolutionAcquisitionOutcome.NO_RESULTS,
            at=NOW + timedelta(seconds=3),
        )


def test_attempt_rejects_invalid_digest_counts_outcomes_and_timestamps() -> None:
    with pytest.raises(InvalidValueObject, match="SHA-256"):
        make_attempt(keyword_fingerprint="not-a-digest")

    attempt = make_attempt()
    with pytest.raises(InvalidValueObject, match="at least one result"):
        attempt.finish(
            outcome=MatchResolutionAcquisitionOutcome.COMPLETED,
            at=NOW,
            result_count=0,
        )
    with pytest.raises(InvalidValueObject, match="requires an error code"):
        attempt.finish(
            outcome=MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE,
            at=NOW,
        )
    with pytest.raises(InvalidValueObject, match="precede its start"):
        attempt.finish(
            outcome=MatchResolutionAcquisitionOutcome.NO_RESULTS,
            at=NOW - timedelta(seconds=1),
        )


def test_denied_and_failed_attempts_require_a_bounded_error_code() -> None:
    attempt = make_attempt()
    denied = attempt.finish(
        outcome=MatchResolutionAcquisitionOutcome.DENIED,
        at=NOW,
        error_code="GOVERNANCE_NOT_APPROVED",
    )
    assert denied.error_code == "GOVERNANCE_NOT_APPROVED"

    with pytest.raises(InvalidValueObject, match="1 to 128"):
        attempt.finish(
            outcome=MatchResolutionAcquisitionOutcome.PERMANENT_FAILURE,
            at=NOW,
            error_code=" " + "x" * 130,
        )


def test_budget_enforces_case_source_and_rolling_window_limits_independently() -> None:
    budget = MatchResolutionAcquisitionBudget()

    assert budget.permits_attempt(
        case_attempt_count=11,
        source_attempt_count=3,
        source_attempts_in_window=3,
    )
    assert not budget.permits_attempt(
        case_attempt_count=12,
        source_attempt_count=0,
        source_attempts_in_window=0,
    )
    assert not budget.permits_attempt(
        case_attempt_count=0,
        source_attempt_count=4,
        source_attempts_in_window=0,
    )
    assert not budget.permits_attempt(
        case_attempt_count=0,
        source_attempt_count=0,
        source_attempts_in_window=4,
    )


def test_budget_returns_increasing_retry_delays_and_stops_at_source_limit() -> None:
    budget = MatchResolutionAcquisitionBudget()

    assert budget.retry_at(failed_attempt_number=1, at=NOW) == NOW + timedelta(seconds=60)
    assert budget.retry_at(failed_attempt_number=2, at=NOW) == NOW + timedelta(seconds=300)
    assert budget.retry_at(failed_attempt_number=3, at=NOW) == NOW + timedelta(seconds=1_800)
    assert budget.retry_at(failed_attempt_number=4, at=NOW) is None
    assert budget.window == timedelta(hours=24)
    assert budget.attempt_lease_seconds == 300


def test_budget_allows_one_attempt_per_source_without_retry_delays() -> None:
    budget = MatchResolutionAcquisitionBudget(
        max_attempts_per_source=1,
        retry_delays_seconds=(),
    )

    assert budget.retry_delays_seconds == ()
    assert budget.retry_at(failed_attempt_number=1, at=NOW) is None


def test_budget_rejects_unbounded_or_incomplete_configuration() -> None:
    with pytest.raises(InvalidValueObject, match="must be positive"):
        MatchResolutionAcquisitionBudget(max_attempts_per_case=0)
    with pytest.raises(InvalidValueObject, match="cover every permitted retry"):
        MatchResolutionAcquisitionBudget(retry_delays_seconds=(60,))
    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        MatchResolutionAcquisitionBudget().retry_at(
            failed_attempt_number=1,
            at=datetime(2026, 12, 26, 8, 0),
        )
