"""Persistence tests for transactional evidence-change wakeups."""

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
    MatchResolutionEvidenceChange,
    OpportunityMatchEvaluation,
    OpportunityMatchEvaluationStatus,
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.persistence.models.matching import (
    MatchResolutionEvidenceChangeModel,
)
from opportunity_agent.persistence.repositories.matching import (
    SqlAlchemyMatchResolutionEvidenceChangeRepository,
    SqlAlchemyOpportunityMatchResolutionCaseRepository,
    _evaluation_to_model,
    _resolution_case_to_model,
)
from opportunity_agent.persistence.repositories.source_assertions import (
    _evidence_change_to_model,
)

NOW = datetime(2026, 12, 25, 23, 0, tzinfo=UTC)


def make_candidate() -> MatchCandidate:
    return MatchCandidate(
        source_item_id=new_entity_id(),
        source_item_version=2,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(5),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="evidence-wakeup-candidate-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.81"),
    )


def make_evaluation(
    *,
    candidate: MatchCandidate | None = None,
    at: datetime = NOW,
) -> OpportunityMatchEvaluation:
    return OpportunityMatchEvaluation.create(
        candidate=candidate or make_candidate(),
        status=OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=(
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=(new_entity_id(),),
                explanation="Trusted identifiers conflict within one canonical snapshot.",
            ),
        ),
        rationale="Identity remains unresolved pending new evidence.",
        compared_source_item_count=2,
        evaluated_at=at,
    )


def make_case(candidate: MatchCandidate | None = None) -> OpportunityMatchResolutionCase:
    evaluation = make_evaluation(candidate=candidate)
    return OpportunityMatchResolutionCase.open(evaluation, at=NOW + timedelta(seconds=1))


def make_event(
    *,
    source_item_id=None,
    source_item_version: int = 2,
    occurred_at: datetime = NOW + timedelta(minutes=1),
) -> MatchResolutionEvidenceChange:
    return MatchResolutionEvidenceChange.create(
        source_item_id=source_item_id or new_entity_id(),
        source_item_version=source_item_version,
        analyzer_version="extractor-v2",
        prompt_version="prompt-v1",
        schema_version="assertions-v2",
        occurred_at=occurred_at,
    )


def _model_for_event(event: MatchResolutionEvidenceChange) -> MatchResolutionEvidenceChangeModel:
    return MatchResolutionEvidenceChangeModel(
        event_id=event.event_id,
        source_item_id=event.source_item_id,
        source_item_version=event.source_item_version,
        analyzer_version=event.analyzer_version,
        prompt_version=event.prompt_version,
        schema_version=event.schema_version,
        occurred_at=event.occurred_at,
        processed_at=event.processed_at,
    )


def test_assertion_persistence_maps_evidence_change_to_outbox_row() -> None:
    event = make_event()

    model = _evidence_change_to_model(event)

    assert isinstance(model, MatchResolutionEvidenceChangeModel)
    assert model.event_id == event.event_id
    assert model.source_item_id == event.source_item_id
    assert model.source_item_version == event.source_item_version
    assert model.analyzer_version == event.analyzer_version
    assert model.occurred_at == event.occurred_at
    assert model.processed_at is None


@pytest.mark.asyncio
async def test_evidence_event_repository_locks_pending_events_before_processing_cutoff() -> None:
    event = make_event()
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(
                scalars=Mock(
                    return_value=SimpleNamespace(all=Mock(return_value=[_model_for_event(event)]))
                )
            )
        )
    )
    repository = SqlAlchemyMatchResolutionEvidenceChangeRepository(session)

    events = await repository.list_pending(limit=10, occurred_before=NOW + timedelta(minutes=2))

    assert events == (event,)
    statement = session.execute.call_args.args[0]
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "match_resolution_evidence_changes.processed_at IS NULL" in compiled
    assert "match_resolution_evidence_changes.occurred_at <=" in compiled
    assert "FOR UPDATE SKIP LOCKED" in compiled


@pytest.mark.asyncio
async def test_evidence_event_repository_marks_only_a_pending_event_processed() -> None:
    event = make_event()
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(scalar_one_or_none=Mock(return_value=event.event_id))
        )
    )
    repository = SqlAlchemyMatchResolutionEvidenceChangeRepository(session)

    await repository.mark_processed(event.event_id, at=NOW + timedelta(minutes=2))

    statement = session.execute.call_args.args[0]
    compiled = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "UPDATE match_resolution_evidence_changes" in compiled
    assert "processed_at IS NULL" in compiled
    assert "RETURNING match_resolution_evidence_changes.event_id" in compiled


@pytest.mark.asyncio
async def test_evidence_event_repository_rejects_unbounded_batches() -> None:
    repository = SqlAlchemyMatchResolutionEvidenceChangeRepository(SimpleNamespace())

    with pytest.raises(ValueError, match="between 1 and 100"):
        await repository.list_pending(limit=101, occurred_before=NOW)


@pytest.mark.asyncio
async def test_repository_wakes_matching_source_or_target_snapshot_and_appends_revision() -> None:
    case = make_case()
    case_model = _resolution_case_to_model(case)
    evaluation_model = _evaluation_to_model(case.current_evaluation)
    event = make_event(
        source_item_id=case.current_evaluation.candidate.source_item_id,
        source_item_version=case.current_evaluation.candidate.source_item_version,
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                SimpleNamespace(all=Mock(return_value=[(case_model, evaluation_model)])),
                SimpleNamespace(scalar_one_or_none=Mock(return_value=case.case_id)),
            ]
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    woken_count = await repository.wake_for_evidence_change(
        event,
        at=NOW + timedelta(minutes=3),
    )

    assert woken_count == 1
    update_statement = session.execute.await_args_list[1].args[0]
    assert "RETURNING opportunity_match_resolution_cases.case_id" in str(
        update_statement.compile(dialect=postgresql.dialect())
    )
    revision = session.add.call_args.args[0]
    assert revision.event_type == "evidence_changed"
    assert revision.status == MatchResolutionCaseStatus.READY_FOR_REEVALUATION.value
    assert revision.revision == 2

    selection = session.execute.await_args_list[0].args[0]
    compiled = str(
        selection.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "canonical_opportunity_source_links" in compiled
    assert "EXISTS" in compiled
    assert "opportunity_match_resolution_cases.status IN" in compiled
    assert "'waiting_for_evidence'" in compiled
    assert "'ready_for_reevaluation'" in compiled
    assert "'resolved'" in compiled
    assert "FOR UPDATE OF opportunity_match_resolution_cases" in compiled
    assert "SKIP LOCKED" not in compiled


@pytest.mark.asyncio
async def test_repository_does_not_wake_case_for_evidence_not_newer_than_evaluation() -> None:
    case = make_case()
    event = make_event(
        source_item_id=case.current_evaluation.candidate.source_item_id,
        source_item_version=case.current_evaluation.candidate.source_item_version,
        occurred_at=case.current_evaluation.evaluated_at,
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(
                all=Mock(
                    return_value=[
                        (
                            _resolution_case_to_model(case),
                            _evaluation_to_model(case.current_evaluation),
                        )
                    ]
                )
            )
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    woken_count = await repository.wake_for_evidence_change(
        event,
        at=NOW + timedelta(minutes=3),
    )

    assert woken_count == 0
    assert session.execute.await_count == 1
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_repository_reopens_resolved_case_when_newer_snapshot_evidence_arrives() -> None:
    candidate = make_candidate()
    initial_case = make_case(candidate)
    decisive_evaluation = OpportunityMatchEvaluation.create(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.DECISIVE_SAME,
        suggested_outcome=MatchOutcome.SAME_OPPORTUNITY,
        basis=(
            MatchBasis(
                criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
                assertion_ids=(new_entity_id(),),
                explanation="The official identity identifier matched at decision time.",
            ),
        ),
        rationale="The exact candidate snapshots were resolved by explicit evidence.",
        compared_source_item_count=2,
        evaluated_at=NOW + timedelta(minutes=1),
    )
    resolved_case = initial_case.resolve(
        decisive_evaluation,
        at=NOW + timedelta(minutes=2),
        rationale="The prior matching decision was persisted.",
    )
    event = make_event(
        source_item_id=candidate.source_item_id,
        source_item_version=candidate.source_item_version,
        occurred_at=NOW + timedelta(minutes=3),
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                SimpleNamespace(
                    all=Mock(
                        return_value=[
                            (
                                _resolution_case_to_model(resolved_case),
                                _evaluation_to_model(decisive_evaluation),
                            )
                        ]
                    )
                ),
                SimpleNamespace(scalar_one_or_none=Mock(return_value=resolved_case.case_id)),
            ]
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    woken_count = await repository.wake_for_evidence_change(
        event,
        at=NOW + timedelta(minutes=4),
    )

    assert woken_count == 1
    revision = session.add.call_args.args[0]
    assert revision.event_type == "evidence_changed"
    assert revision.status == MatchResolutionCaseStatus.READY_FOR_REEVALUATION.value
    assert revision.revision == 3
    assert revision.closure_rationale is None


@pytest.mark.asyncio
async def test_repository_parks_same_unresolved_evaluation_after_ready_case_is_rechecked() -> None:
    case = make_case()
    ready_case = case.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(minutes=1),
        at=NOW + timedelta(minutes=2),
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                SimpleNamespace(
                    scalar_one_or_none=Mock(return_value=_resolution_case_to_model(ready_case))
                ),
                SimpleNamespace(
                    scalar_one_or_none=Mock(
                        return_value=_evaluation_to_model(case.current_evaluation)
                    )
                ),
                SimpleNamespace(scalar_one_or_none=Mock(return_value=case.case_id)),
            ]
        ),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyOpportunityMatchResolutionCaseRepository(session)

    parked = await repository.synchronize(
        case.current_evaluation,
        occurred_at=NOW + timedelta(minutes=3),
        closure_rationale=case.current_evaluation.rationale,
    )

    assert parked is not None
    assert parked.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
    assert parked.revision == 3
    assert session.execute.await_count == 3
    revision = session.add.call_args.args[0]
    assert revision.event_type == "evidence_refreshed"
