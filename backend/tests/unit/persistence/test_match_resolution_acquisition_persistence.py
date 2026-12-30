"""Persistence tests for budget-reserved identity evidence acquisition attempts."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql

from opportunity_agent.domain.matching import (
    CandidateRetrievalMethod,
    MatchBasis,
    MatchCandidate,
    MatchCriterion,
    MatchOutcome,
    MatchResolutionAcquisitionAttempt,
    MatchResolutionAcquisitionBudget,
    MatchResolutionAcquisitionOutcome,
    OpportunityMatchEvaluation,
    OpportunityMatchEvaluationStatus,
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.persistence.models.matching import (
    MatchResolutionAcquisitionAttemptModel,
)
from opportunity_agent.persistence.repositories.matching import (
    SqlAlchemyMatchResolutionAcquisitionAttemptRepository,
    _acquisition_attempt_from_model,
    _acquisition_attempt_to_model,
    _resolution_case_to_model,
)

NOW = datetime(2026, 12, 26, 8, 0, tzinfo=UTC)


def make_case() -> OpportunityMatchResolutionCase:
    candidate = MatchCandidate(
        source_item_id=new_entity_id(),
        source_item_version=3,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(5),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="acquisition-test-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.82"),
    )
    evaluation = OpportunityMatchEvaluation.create(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=(
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=(new_entity_id(),),
                explanation="Independent source evidence is still required.",
            ),
        ),
        rationale="The identity remains unresolved.",
        compared_source_item_count=2,
        evaluated_at=NOW,
    )
    return OpportunityMatchResolutionCase.open(evaluation, at=NOW + timedelta(seconds=1))


def make_attempt(**overrides: object) -> MatchResolutionAcquisitionAttempt:
    values: dict[str, object] = {
        "case_id": new_entity_id(),
        "case_revision": 1,
        "source_id": new_entity_id(),
        "connector_id": "grants-gov-api-v1",
        "attempt_number": 1,
        "keyword_fingerprint": "b" * 64,
        "at": NOW,
    }
    values.update(overrides)
    return MatchResolutionAcquisitionAttempt.start(**values)  # type: ignore[arg-type]


def test_attempt_row_mapping_round_trip_preserves_retry_and_terminal_metadata() -> None:
    attempt = make_attempt().finish(
        outcome=MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE,
        at=NOW + timedelta(seconds=2),
        error_code="UPSTREAM_TIMEOUT",
        retry_at=NOW + timedelta(minutes=1),
    )

    model = _acquisition_attempt_to_model(attempt)
    restored = _acquisition_attempt_from_model(model)

    assert isinstance(model, MatchResolutionAcquisitionAttemptModel)
    assert restored == attempt
    assert model.keyword_fingerprint == "b" * 64
    assert model.retry_at == NOW + timedelta(minutes=1)
    assert model.outcome == "transient_failure"


def test_attempt_row_mapping_rejects_unknown_persisted_outcomes() -> None:
    model = _acquisition_attempt_to_model(make_attempt())
    model.outcome = "invented"
    model.completed_at = NOW + timedelta(seconds=1)

    from opportunity_agent.persistence.errors import PersistenceMappingError

    with pytest.raises(PersistenceMappingError, match="malformed"):
        _acquisition_attempt_from_model(model)


@pytest.mark.asyncio
async def test_reserve_attempt_locks_case_checks_three_budgets_and_persists_start() -> None:
    case = make_case()
    case_model = _resolution_case_to_model(case)
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                SimpleNamespace(scalar_one_or_none=Mock(return_value=case_model)),
                SimpleNamespace(),  # Per-source advisory lock.
                SimpleNamespace(scalar_one_or_none=Mock(return_value=None)),
                SimpleNamespace(scalar_one=Mock(return_value=0)),
                SimpleNamespace(scalar_one=Mock(return_value=0)),
                SimpleNamespace(scalar_one=Mock(return_value=0)),
            ]
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyMatchResolutionAcquisitionAttemptRepository(session)

    attempt = await repository.reserve_attempt(
        case_id=case.case_id,
        case_revision=case.revision,
        source_id=new_entity_id(),
        connector_id="grants-gov-api-v1",
        keyword_fingerprint="c" * 64,
        at=NOW + timedelta(minutes=1),
        budget=MatchResolutionAcquisitionBudget(),
    )

    assert attempt is not None
    assert attempt.case_id == case.case_id
    assert attempt.case_revision == case.revision
    assert attempt.attempt_number == 1
    assert attempt.outcome is None
    lock_statement = session.execute.await_args_list[0].args[0]
    assert "FOR UPDATE" in str(lock_statement.compile(dialect=postgresql.dialect()))
    source_budget_lock = session.execute.await_args_list[1].args[0]
    assert "pg_advisory_xact_lock" in str(source_budget_lock)
    assert "matching-acquisition-source:" in str(source_budget_lock)
    row = session.add.call_args.args[0]
    assert isinstance(row, MatchResolutionAcquisitionAttemptModel)
    assert row.attempt_id == attempt.attempt_id
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("latest_revision", "requested_revision", "expected_attempt"),
    [(1, 1, False), (1, 2, True)],
)
async def test_retry_backoff_only_blocks_the_same_case_revision(
    latest_revision: int,
    requested_revision: int,
    expected_attempt: bool,
) -> None:
    case = make_case()
    case_model = _resolution_case_to_model(case)
    case_model.revision = requested_revision
    source_id = new_entity_id()
    latest_attempt = make_attempt(
        case_id=case.case_id,
        case_revision=latest_revision,
        source_id=source_id,
        attempt_number=1,
        at=NOW,
    ).finish(
        outcome=MatchResolutionAcquisitionOutcome.TRANSIENT_FAILURE,
        at=NOW + timedelta(seconds=10),
        error_code="UPSTREAM_TIMEOUT",
        retry_at=NOW + timedelta(minutes=2),
    )
    latest_model = _acquisition_attempt_to_model(latest_attempt)
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                SimpleNamespace(scalar_one_or_none=Mock(return_value=case_model)),
                SimpleNamespace(),  # Per-source advisory lock.
                SimpleNamespace(scalar_one_or_none=Mock(return_value=latest_model)),
                SimpleNamespace(scalar_one=Mock(return_value=1)),
                SimpleNamespace(scalar_one=Mock(return_value=1)),
                SimpleNamespace(scalar_one=Mock(return_value=1)),
            ]
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyMatchResolutionAcquisitionAttemptRepository(session)

    result = await repository.reserve_attempt(
        case_id=case.case_id,
        case_revision=requested_revision,
        source_id=source_id,
        connector_id="grants-gov-api-v1",
        keyword_fingerprint="e" * 64,
        at=NOW + timedelta(seconds=20),
        budget=MatchResolutionAcquisitionBudget(),
    )

    assert (result is not None) is expected_attempt
    if expected_attempt:
        assert result is not None
        assert result.case_revision == requested_revision
        assert result.attempt_number == 2
        session.add.assert_called_once()
        session.flush.assert_awaited_once()
    else:
        assert result is None
        assert session.execute.await_count == 3
        session.add.assert_not_called()
        session.flush.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("elapsed_seconds", "expected_recovery"),
    [(299, False), (300, True)],
)
async def test_reservation_recovers_a_lease_only_at_or_after_its_expiry(
    elapsed_seconds: int,
    expected_recovery: bool,
) -> None:
    case = make_case()
    case_model = _resolution_case_to_model(case)
    source_id = new_entity_id()
    started = make_attempt(
        case_id=case.case_id,
        case_revision=case.revision,
        source_id=source_id,
        attempt_number=1,
        at=NOW,
    )
    started_model = _acquisition_attempt_to_model(started)
    side_effects = [
        SimpleNamespace(scalar_one_or_none=Mock(return_value=case_model)),
        SimpleNamespace(),  # Per-source advisory lock.
        SimpleNamespace(scalar_one_or_none=Mock(return_value=started_model)),
    ]
    if expected_recovery:
        side_effects.append(
            SimpleNamespace(scalar_one_or_none=Mock(return_value=started.attempt_id))
        )
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=side_effects),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyMatchResolutionAcquisitionAttemptRepository(session)

    result = await repository.reserve_attempt(
        case_id=case.case_id,
        case_revision=case.revision,
        source_id=source_id,
        connector_id="grants-gov-api-v1",
        keyword_fingerprint="f" * 64,
        at=NOW + timedelta(seconds=elapsed_seconds),
        budget=MatchResolutionAcquisitionBudget(),
    )

    assert result is None
    assert session.execute.await_count == (4 if expected_recovery else 3)
    session.add.assert_not_called()
    session.flush.assert_not_awaited()
    if expected_recovery:
        recovery_statement = session.execute.await_args_list[3].args[0]
        compiled = str(recovery_statement.compile(dialect=postgresql.dialect()))
        assert "UPDATE match_resolution_acquisition_attempts" in compiled
        assert "completed_at IS NULL" in compiled
        assert recovery_statement._values is not None
        assert any(column.key == "error_code" for column in recovery_statement._values)


@pytest.mark.asyncio
async def test_reserve_attempt_refuses_stale_or_closed_case_before_counting_budget() -> None:
    case = make_case()
    case_model = _resolution_case_to_model(case)
    case_model.revision += 1
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=case_model))
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyMatchResolutionAcquisitionAttemptRepository(session)

    result = await repository.reserve_attempt(
        case_id=case.case_id,
        case_revision=case.revision,
        source_id=new_entity_id(),
        connector_id="grants-gov-api-v1",
        keyword_fingerprint="d" * 64,
        at=NOW + timedelta(minutes=1),
        budget=MatchResolutionAcquisitionBudget(),
    )

    assert result is None
    session.execute.assert_awaited_once()
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_finish_attempt_uses_compare_and_swap_for_one_open_row() -> None:
    started = make_attempt()
    finished = started.finish(
        outcome=MatchResolutionAcquisitionOutcome.COMPLETED,
        at=NOW + timedelta(seconds=4),
        result_count=2,
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=finished.attempt_id))
        )
    )
    repository = SqlAlchemyMatchResolutionAcquisitionAttemptRepository(session)

    await repository.finish_attempt(finished)

    statement = session.execute.call_args.args[0]
    compiled = str(statement.compile(dialect=postgresql.dialect()))
    assert "UPDATE match_resolution_acquisition_attempts" in compiled
    assert "completed_at IS NULL" in compiled
    assert "RETURNING match_resolution_acquisition_attempts.attempt_id" in compiled


@pytest.mark.asyncio
async def test_list_attempts_returns_rows_in_reservation_order() -> None:
    attempt = make_attempt()
    model = _acquisition_attempt_to_model(attempt)
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(
                scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[model])))
            )
        )
    )
    repository = SqlAlchemyMatchResolutionAcquisitionAttemptRepository(session)

    rows = await repository.list_for_case(attempt.case_id)

    assert rows == (attempt,)
    statement = session.execute.call_args.args[0]
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "ORDER BY match_resolution_acquisition_attempts.started_at" in compiled
    assert "LIMIT 100" in compiled


@pytest.mark.asyncio
async def test_list_attempts_supports_bounded_history_pages() -> None:
    attempt = make_attempt()
    model = _acquisition_attempt_to_model(attempt)
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(
                scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[model])))
            )
        )
    )
    repository = SqlAlchemyMatchResolutionAcquisitionAttemptRepository(session)

    rows = await repository.list_for_case(attempt.case_id, limit=10, offset=2)

    assert rows == (attempt,)
    compiled = str(
        session.execute.call_args.args[0].compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "LIMIT 10" in compiled
    assert "OFFSET 2" in compiled

    with pytest.raises(ValueError, match="between 1 and 100"):
        await repository.list_for_case(attempt.case_id, limit=0)
    with pytest.raises(ValueError, match="offset"):
        await repository.list_for_case(attempt.case_id, limit=10, offset=10_001)


@pytest.mark.asyncio
async def test_count_attempts_returns_total_for_case() -> None:
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one=Mock(return_value=5)))
    )
    repository = SqlAlchemyMatchResolutionAcquisitionAttemptRepository(session)

    count = await repository.count_for_case(make_attempt().case_id)

    assert count == 5
    compiled = str(
        session.execute.call_args.args[0].compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "count(*)" in compiled.lower()
    assert "match_resolution_acquisition_attempts.case_id" in compiled
