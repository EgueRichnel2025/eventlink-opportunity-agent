"""Persistence mapping and retrieval query tests for pre-canonical deduplication."""

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.source_item_deduplication_candidate_evaluation import (  # noqa: E501
    SourceItemDeduplicationCandidateEvaluation,
)
from opportunity_agent.domain.matching.entities.source_item_deduplication_decision import (
    SourceItemDeduplicationDecision,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.source_item_deduplication_outcome import (
    SourceItemDeduplicationOutcome,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.persistence.errors import (
    PersistenceMappingError,
    SourceItemDeduplicationIdempotencyConflict,
)
from opportunity_agent.persistence.repositories.matching import SqlAlchemyMatchCandidateRepository
from opportunity_agent.persistence.repositories.source_item_deduplication_decisions import (
    SqlAlchemySourceItemDeduplicationDecisionRepository,
    _decision_from_model,
    _decision_to_model,
)

NOW = datetime(2026, 12, 28, 12, 0, tzinfo=UTC)


def make_decision():
    source_item_id = new_entity_id()
    target_id = new_entity_id()
    assertion_ids = (new_entity_id(), new_entity_id())
    candidate = MatchCandidate(
        source_item_id=source_item_id,
        source_item_version=1,
        opportunity_id=target_id,
        opportunity_version=OpportunityVersion(2),
        retrieval_methods=frozenset({CandidateRetrievalMethod.EXACT_EXTERNAL_IDENTIFIER}),
        retrieval_version="precanonical-test-v1",
        retrieved_at=NOW,
        retrieval_score=None,
    )
    basis = MatchBasis(
        criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
        assertion_ids=assertion_ids,
        explanation="Both sides explicitly declare the same trusted identifier.",
    )
    evaluation = SourceItemDeduplicationCandidateEvaluation(
        candidate=candidate,
        outcome=MatchOutcome.SAME_OPPORTUNITY,
        basis=(basis,),
        rationale="Same official identifier.",
    )
    return SourceItemDeduplicationDecision.create(
        evaluation_key="f" * 64,
        source_item_id=source_item_id,
        source_item_version=1,
        validation_assessment_id=new_entity_id(),
        outcome=SourceItemDeduplicationOutcome.LINK_TO_EXISTING,
        candidates=(evaluation,),
        selected_opportunity_id=target_id,
        selected_opportunity_version=OpportunityVersion(2),
        strategy_version="precanonical-test-v1",
        evaluated_at=NOW,
    )


def test_precanonical_decision_row_round_trips_all_candidate_evidence():
    decision = make_decision()
    row = _decision_to_model(decision)
    restored = _decision_from_model(row)
    assert restored == decision
    assert row.outcome == "LINK_TO_EXISTING"
    assert row.candidates_json[0]["outcome"] == "same_opportunity"
    assert len(row.basis_json) == 1


def test_precanonical_decision_row_rejects_basis_json_that_does_not_match_candidates():
    row = _decision_to_model(make_decision())
    row.basis_json = []
    with pytest.raises(PersistenceMappingError, match="does not match"):
        _decision_from_model(row)


@pytest.mark.asyncio
async def test_precanonical_candidate_query_uses_explicit_identity_and_current_canonical_rows():
    source_item_id = new_entity_id()
    target_id = new_entity_id()
    session = Mock()
    session.execute = AsyncMock(
        return_value=SimpleNamespace(
            all=lambda: [
                SimpleNamespace(
                    opportunity_id=target_id,
                    opportunity_version=2,
                    retrieval_score=0.0,
                    same_organizer=False,
                    same_category=False,
                    exact_identifier=True,
                )
            ]
        )
    )
    repository = SqlAlchemyMatchCandidateRepository(session)
    candidates = await repository.retrieve_for_source_item(
        source_item_id=source_item_id,
        source_item_version=1,
        title="Research fellowship",
        category="scholarship",
        organizer=None,
        trusted_identity_claims=(("opportunity.identifier", "DOE-FOA-2027-001"),),
        retrieved_at=NOW,
        retrieval_version="precanonical-test-v1",
        similarity_threshold=Decimal("0.35"),
        limit=50,
    )
    assert len(candidates) == 1
    assert candidates[0].opportunity_id == target_id
    assert candidates[0].retrieval_methods == frozenset(
        {CandidateRetrievalMethod.EXACT_EXTERNAL_IDENTIFIER}
    )
    statement = session.execute.await_args.args[0]
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert "extracted_assertions" in sql
    assert "canonical_opportunity_source_links" in sql
    assert "canonical_opportunities.current_version" in sql
    assert "extracted_assertions.status" in sql
    assert "to_jsonb" in sql


@pytest.mark.asyncio
async def test_append_repository_returns_identical_decision_on_same_key_retry():
    decision = make_decision()
    stored_model = _decision_to_model(decision)
    session = Mock()
    session.execute = AsyncMock(
        side_effect=[
            Mock(),
            SimpleNamespace(scalar_one_or_none=lambda: stored_model),
        ]
    )
    session.add = Mock()
    session.flush = AsyncMock()
    repository = SqlAlchemySourceItemDeduplicationDecisionRepository(session)

    persisted, created = await repository.add_or_get(decision)

    assert persisted == decision
    assert created is False
    session.add.assert_not_called()
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_append_repository_rejects_different_decision_for_existing_key():
    decision = make_decision()
    conflicting = SourceItemDeduplicationDecision.create(
        evaluation_key=decision.evaluation_key,
        source_item_id=decision.source_item_id,
        source_item_version=decision.source_item_version,
        validation_assessment_id=decision.validation_assessment_id,
        outcome=SourceItemDeduplicationOutcome.REVIEW_REQUIRED,
        candidates=(),
        strategy_version=decision.strategy_version,
        evaluated_at=NOW,
        reasons=("trusted_identity_evidence_missing",),
    )
    stored_model = _decision_to_model(conflicting)
    session = Mock()
    session.execute = AsyncMock(
        side_effect=[
            Mock(),
            SimpleNamespace(scalar_one_or_none=lambda: stored_model),
        ]
    )
    session.add = Mock()
    session.flush = AsyncMock()
    repository = SqlAlchemySourceItemDeduplicationDecisionRepository(session)

    with pytest.raises(SourceItemDeduplicationIdempotencyConflict):
        await repository.add_or_get(decision)
    session.add.assert_not_called()
    session.flush.assert_not_awaited()
