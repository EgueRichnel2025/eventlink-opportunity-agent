"""SQL mapping and repository tests for autonomous matching resolution cases."""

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
    MatchResolutionCaseStatus,
    OpportunityMatchEvaluation,
    OpportunityMatchEvaluationStatus,
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.persistence.models.matching import (
    OpportunityMatchResolutionCaseRevisionModel,
)
from opportunity_agent.persistence.repositories.matching import (
    SqlAlchemyOpportunityMatchResolutionCaseRepository,
    _evaluation_to_model,
    _resolution_case_from_models,
    _resolution_case_revision_from_model,
    _resolution_case_revision_to_model,
    _resolution_case_to_model,
)

NOW = datetime(2026, 12, 25, 22, 30, tzinfo=UTC)


def make_candidate() -> MatchCandidate:
    return MatchCandidate(
        source_item_id=new_entity_id(),
        source_item_version=3,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(5),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="resolution-candidate-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.83"),
    )


def make_evaluation(
    *,
    candidate: MatchCandidate | None = None,
    status: OpportunityMatchEvaluationStatus = OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
    at: datetime = NOW,
    policy_version: str = "identity-evidence-v1",
) -> OpportunityMatchEvaluation:
    if status in {
        OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        OpportunityMatchEvaluationStatus.UNCERTAIN,
    }:
        outcome = MatchOutcome.UNCERTAIN_MATCH
        basis = (
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=(new_entity_id(),),
                explanation="The identity remains unresolved by explicit source evidence.",
            ),
        )
    elif status is OpportunityMatchEvaluationStatus.DECISIVE_SAME:
        outcome = MatchOutcome.SAME_OPPORTUNITY
        basis = (
            MatchBasis(
                criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
                assertion_ids=(new_entity_id(),),
                explanation="Both snapshots share the official identifier.",
            ),
        )
    elif status is OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT:
        outcome = MatchOutcome.DISTINCT_OPPORTUNITY
        basis = (
            MatchBasis(
                criterion=MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
                assertion_ids=(new_entity_id(),),
                explanation="The snapshots carry different official identifiers.",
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
        rationale=f"Evaluation: {status.value}",
        compared_source_item_count=2,
        evaluated_at=at,
        evaluation_version=policy_version,
    )


def make_case(
    *,
    candidate: MatchCandidate | None = None,
) -> OpportunityMatchResolutionCase:
    evaluation = make_evaluation(candidate=candidate)
    return OpportunityMatchResolutionCase.open(evaluation, at=NOW + timedelta(seconds=1))


def scalar_result(value):
    return SimpleNamespace(scalar_one_or_none=Mock(return_value=value))


def test_resolution_case_row_round_trips_current_evaluation_and_candidate_key() -> None:
    case = make_case()
    case_model = _resolution_case_to_model(case)
    evaluation_model = _evaluation_to_model(case.current_evaluation)

    restored = _resolution_case_from_models(case_model, evaluation_model)

    assert restored == case
    assert case_model.case_fingerprint == case.case_fingerprint
    assert case_model.status == "waiting_for_evidence"
    assert case_model.resume_condition == "relevant_evidence_changed"
    assert case_model.current_evaluation_id == case.current_evaluation.evaluation_id


def test_resolution_case_mapping_rejects_candidate_reference_mismatch() -> None:
    case = make_case()
    case_model = _resolution_case_to_model(case)
    evaluation_model = _evaluation_to_model(case.current_evaluation)
    case_model.opportunity_version += 1

    with pytest.raises(Exception, match="does not match its current evaluation"):
        _resolution_case_from_models(case_model, evaluation_model)


def test_resolution_case_revision_row_is_an_immutable_open_event() -> None:
    case = make_case()

    revision = _resolution_case_revision_to_model(
        case,
        event_type="opened",
        occurred_at=case.opened_at,
    )

    assert isinstance(revision, OpportunityMatchResolutionCaseRevisionModel)
    assert revision.case_id == case.case_id
    assert revision.revision == 1
    assert revision.event_type == "opened"
    assert revision.status == MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE.value
    assert revision.evaluation_id == case.current_evaluation.evaluation_id
    assert revision.closure_rationale is None


@pytest.mark.asyncio
async def test_repository_opens_unresolved_case_once_with_unique_pair_conflict_target() -> None:
    evaluation = make_evaluation()
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                scalar_result(None),
                scalar_result(new_entity_id()),
            ]
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    case = await repository.synchronize(
        evaluation,
        occurred_at=NOW + timedelta(seconds=1),
        closure_rationale=evaluation.rationale,
    )

    assert case is not None
    assert case.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
    assert session.execute.await_count == 2
    insert_statement = session.execute.await_args_list[1].args[0]
    compiled = str(insert_statement.compile(dialect=postgresql.dialect()))
    assert (
        "ON CONFLICT (source_item_id, source_item_version, opportunity_id, opportunity_version) "
        "DO NOTHING"
    ) in compiled
    revision = session.add.call_args.args[0]
    assert revision.event_type == "opened"
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_repository_coalesces_identical_unresolved_evaluation_without_new_revision() -> None:
    case = make_case()
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[scalar_result(_resolution_case_to_model(case))]),
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    current_evaluation_model = _evaluation_to_model(case.current_evaluation)
    session.execute.side_effect = [
        scalar_result(_resolution_case_to_model(case)),
        scalar_result(current_evaluation_model),
    ]

    restored = await repository.synchronize(
        case.current_evaluation,
        occurred_at=NOW + timedelta(minutes=1),
        closure_rationale=case.current_evaluation.rationale,
    )

    assert restored == case
    assert session.execute.await_count == 2


@pytest.mark.asyncio
async def test_repository_does_not_reopen_closed_case_on_old_evaluation_redelivery() -> None:
    candidate = make_candidate()
    initial_case = make_case(candidate=candidate)
    decisive_evaluation = make_evaluation(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.DECISIVE_SAME,
        at=NOW + timedelta(minutes=1),
    )
    resolved_case = initial_case.resolve(
        decisive_evaluation,
        at=NOW + timedelta(minutes=2),
        rationale="Newer explicit evidence established the same opportunity.",
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                scalar_result(_resolution_case_to_model(resolved_case)),
                scalar_result(new_entity_id()),
                scalar_result(_evaluation_to_model(decisive_evaluation)),
            ]
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    restored = await repository.synchronize(
        initial_case.current_evaluation,
        occurred_at=NOW + timedelta(minutes=3),
        closure_rationale=initial_case.current_evaluation.rationale,
    )

    assert restored == resolved_case
    assert restored.status is MatchResolutionCaseStatus.RESOLVED
    assert restored.revision == 2
    assert session.execute.await_count == 3
    session.add.assert_not_called()
    session.flush.assert_not_awaited()
    duplicate_lookup = session.execute.await_args_list[1].args[0]
    assert "opportunity_match_resolution_case_revisions.evaluation_id" in str(
        duplicate_lookup.compile(dialect=postgresql.dialect())
    )


@pytest.mark.asyncio
async def test_repository_refreshes_case_for_new_evidence_and_appends_revision() -> None:
    candidate = make_candidate()
    case = make_case(candidate=candidate)
    refreshed_evaluation = make_evaluation(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.UNCERTAIN,
        at=NOW + timedelta(minutes=1),
        policy_version="identity-evidence-v2",
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                scalar_result(_resolution_case_to_model(case)),
                scalar_result(_evaluation_to_model(case.current_evaluation)),
                scalar_result(case.case_id),
            ]
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    refreshed = await repository.synchronize(
        refreshed_evaluation,
        occurred_at=NOW + timedelta(minutes=2),
        closure_rationale=refreshed_evaluation.rationale,
    )

    assert refreshed is not None
    assert refreshed.revision == 2
    assert refreshed.current_evaluation == refreshed_evaluation
    assert refreshed.trigger_reason.value == "identity_evidence_unresolved"
    update_statement = session.execute.await_args_list[2].args[0]
    assert "RETURNING opportunity_match_resolution_cases.case_id" in str(
        update_statement.compile(dialect=postgresql.dialect())
    )
    revision = session.add.call_args.args[0]
    assert revision.event_type == "evidence_refreshed"
    assert revision.revision == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "expected_status", "expected_event"),
    [
        (
            OpportunityMatchEvaluationStatus.DECISIVE_SAME,
            MatchResolutionCaseStatus.RESOLVED,
            "resolved",
        ),
        (
            OpportunityMatchEvaluationStatus.STALE_CANDIDATE,
            MatchResolutionCaseStatus.SUPERSEDED,
            "superseded",
        ),
    ],
)
async def test_repository_closes_case_only_for_decisive_or_stale_evaluation(
    status,
    expected_status,
    expected_event,
) -> None:
    candidate = make_candidate()
    case = make_case(candidate=candidate)
    closing_evaluation = make_evaluation(
        candidate=candidate,
        status=status,
        at=NOW + timedelta(minutes=1),
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                scalar_result(_resolution_case_to_model(case)),
                scalar_result(_evaluation_to_model(case.current_evaluation)),
                scalar_result(case.case_id),
            ]
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    closed = await repository.synchronize(
        closing_evaluation,
        occurred_at=NOW + timedelta(minutes=2),
        closure_rationale="New evaluation establishes the terminal disposition.",
    )

    assert closed is not None
    assert closed.status is expected_status
    assert closed.closed_at == NOW + timedelta(minutes=2)
    revision = session.add.call_args.args[0]
    assert revision.event_type == expected_event


@pytest.mark.asyncio
async def test_repository_lists_only_waiting_cases_with_bounded_limit() -> None:
    case = make_case()
    case_model = _resolution_case_to_model(case)
    evaluation_model = _evaluation_to_model(case.current_evaluation)
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(all=Mock(return_value=[(case_model, evaluation_model)]))
        )
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    rows = await repository.list_waiting_for_evidence(limit=20, offset=5)

    assert rows == (case,)
    statement = session.execute.call_args.args[0]
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "opportunity_match_resolution_cases.status = 'waiting_for_evidence'" in compiled
    assert "opportunity_match_resolution_cases.acquisition_checked_at ASC NULLS FIRST" in compiled
    assert "FOR UPDATE OF opportunity_match_resolution_cases SKIP LOCKED" in compiled
    assert "LIMIT" in compiled
    assert "OFFSET 5" in compiled

    with pytest.raises(ValueError, match="between 1 and 100"):
        await repository.list_waiting_for_evidence(limit=0)
    with pytest.raises(ValueError, match="offset"):
        await repository.list_waiting_for_evidence(limit=10, offset=10_001)


@pytest.mark.asyncio
async def test_repository_marks_only_waiting_cases_as_acquisition_checked() -> None:
    first_case_id = new_entity_id()
    second_case_id = new_entity_id()
    session = SimpleNamespace(execute=AsyncMock())
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    await repository.mark_acquisition_checked((first_case_id, second_case_id), at=NOW)

    statement = session.execute.call_args.args[0]
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "UPDATE opportunity_match_resolution_cases" in compiled
    assert "acquisition_checked_at='2026-12-25 22:30:00+00:00'" in compiled
    assert "status = 'waiting_for_evidence'" in compiled
    assert str(first_case_id) in compiled
    assert str(second_case_id) in compiled

    session.execute.reset_mock()
    await repository.mark_acquisition_checked((), at=NOW)
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_repository_counts_only_waiting_cases() -> None:
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one=Mock(return_value=4)))
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    count = await repository.count_waiting_for_evidence()

    assert count == 4
    statement = session.execute.call_args.args[0]
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "count(*)" in compiled.lower()
    assert "opportunity_match_resolution_cases.status = 'waiting_for_evidence'" in compiled


def test_revision_model_constraint_matches_deferred_event_migration() -> None:
    constraint = next(
        constraint
        for constraint in OpportunityMatchResolutionCaseRevisionModel.__table__.constraints
        if constraint.name == "ck_match_resolution_case_revisions_event_type"
    )

    assert constraint.sqltext is not None
    assert "reevaluation_deferred" in str(constraint.sqltext)


@pytest.mark.asyncio
async def test_repository_lists_waiting_and_ready_cases_without_claiming_work() -> None:
    waiting_case = make_case()
    ready_case = waiting_case.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(seconds=2),
        at=NOW + timedelta(seconds=3),
    )
    rows = [
        (
            _resolution_case_to_model(case),
            _evaluation_to_model(case.current_evaluation),
        )
        for case in (waiting_case, ready_case)
    ]
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(all=Mock(return_value=rows)))
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    listed = await repository.list_open_for_review(limit=10, offset=5)

    assert listed == (waiting_case, ready_case)
    statement = session.execute.call_args.args[0]
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "status IN ('waiting_for_evidence', 'ready_for_reevaluation')" in compiled
    assert "ORDER BY opportunity_match_resolution_cases.updated_at" in compiled
    assert "opportunity_match_resolution_cases.case_id" in compiled
    assert "LIMIT 10" in compiled
    assert "OFFSET 5" in compiled
    assert "FOR UPDATE" not in compiled

    with pytest.raises(ValueError, match="between 1 and 100"):
        await repository.list_open_for_review(limit=0)
    with pytest.raises(ValueError, match="offset"):
        await repository.list_open_for_review(limit=10, offset=10_001)


@pytest.mark.asyncio
async def test_repository_counts_waiting_and_ready_cases_together() -> None:
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one=Mock(return_value=7)))
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    count = await repository.count_open_for_review()

    assert count == 7
    statement = session.execute.call_args.args[0]
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "count(*)" in compiled.lower()
    assert "status IN ('waiting_for_evidence', 'ready_for_reevaluation')" in compiled


@pytest.mark.asyncio
async def test_repository_loads_case_detail_by_identifier_with_current_evaluation() -> None:
    case = make_case()
    case_model = _resolution_case_to_model(case)
    evaluation_model = _evaluation_to_model(case.current_evaluation)
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[scalar_result(case_model), scalar_result(evaluation_model)])
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    restored = await repository.get_by_id(case.case_id)

    assert restored == case
    assert session.execute.await_count == 2
    lookup = session.execute.await_args_list[0].args[0]
    assert "opportunity_match_resolution_cases.case_id" in str(
        lookup.compile(dialect=postgresql.dialect())
    )


@pytest.mark.asyncio
async def test_repository_returns_none_for_unknown_case_identifier() -> None:
    session = SimpleNamespace(execute=AsyncMock(return_value=scalar_result(None)))
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    assert await repository.get_by_id(new_entity_id()) is None
    assert session.execute.await_count == 1


def test_case_revision_persistence_mapping_round_trips_typed_audit_values() -> None:
    case = make_case()
    model = _resolution_case_revision_to_model(
        case,
        event_type="opened",
        occurred_at=case.opened_at,
    )

    restored = _resolution_case_revision_from_model(model)

    assert restored.case_id == case.case_id
    assert restored.revision == 1
    assert restored.event_type.value == "opened"
    assert restored.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
    assert restored.evaluation_id == case.current_evaluation.evaluation_id


@pytest.mark.asyncio
async def test_repository_lists_case_revisions_oldest_first_with_bounded_pagination() -> None:
    waiting = make_case()
    ready = waiting.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(seconds=2),
        at=NOW + timedelta(seconds=3),
    )
    models = [
        _resolution_case_revision_to_model(
            waiting,
            event_type="opened",
            occurred_at=waiting.opened_at,
        ),
        _resolution_case_revision_to_model(
            ready,
            event_type="evidence_changed",
            occurred_at=ready.updated_at,
        ),
    ]
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(
                scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=models)))
            )
        )
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    revisions = await repository.list_revisions(waiting.case_id, limit=10, offset=3)

    assert tuple(item.revision for item in revisions) == (1, 2)
    assert tuple(item.event_type.value for item in revisions) == ("opened", "evidence_changed")
    statement = session.execute.call_args.args[0]
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "ORDER BY opportunity_match_resolution_case_revisions.revision" in compiled
    assert "LIMIT 10" in compiled
    assert "OFFSET 3" in compiled

    with pytest.raises(ValueError, match="between 1 and 100"):
        await repository.list_revisions(waiting.case_id, limit=0)
    with pytest.raises(ValueError, match="offset"):
        await repository.list_revisions(waiting.case_id, limit=10, offset=10_001)


@pytest.mark.asyncio
async def test_repository_counts_case_revisions() -> None:
    session = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one=Mock(return_value=6)))
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    count = await repository.count_revisions(new_entity_id())

    assert count == 6
    compiled = str(
        session.execute.call_args.args[0].compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "count(*)" in compiled.lower()
    assert "opportunity_match_resolution_case_revisions.case_id" in compiled
