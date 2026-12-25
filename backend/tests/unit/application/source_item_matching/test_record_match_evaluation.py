"""Tests for idempotent persistence of all evidence evaluation outcomes."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from opportunity_agent.application.contracts.commands.record_opportunity_match_evaluation import (
    RecordOpportunityMatchEvaluationCommand,
)
from opportunity_agent.application.contracts.results.opportunity_match_evaluation_results import (
    EvaluateOpportunityMatchCandidateResult,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    RecordOpportunityMatchEvaluation,
)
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

NOW = datetime(2026, 12, 25, 21, 0, tzinfo=UTC)


def make_candidate() -> MatchCandidate:
    return MatchCandidate(
        source_item_id=new_entity_id(),
        source_item_version=4,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(3),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="canonical-title-trigram-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.8"),
    )


def make_result(
    candidate: MatchCandidate | None = None,
) -> EvaluateOpportunityMatchCandidateResult:
    return EvaluateOpportunityMatchCandidateResult(
        candidate=candidate or make_candidate(),
        status=OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=(
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=(new_entity_id(), new_entity_id()),
                explanation="Two explicit identity values conflict within one snapshot.",
            ),
        ),
        rationale="The source snapshot contains conflicting trusted identity values.",
        compared_source_item_count=2,
    )


class MemoryMatchEvaluationRepository:
    def __init__(self) -> None:
        self.evaluations: dict[str, OpportunityMatchEvaluation] = {}

    async def find_by_fingerprint(self, fingerprint: str):
        return self.evaluations.get(fingerprint)

    async def add_if_absent(self, evaluation: OpportunityMatchEvaluation) -> bool:
        if evaluation.fingerprint in self.evaluations:
            return False
        self.evaluations[evaluation.fingerprint] = evaluation
        return True


class MemoryMatchingUnitOfWork:
    def __init__(self) -> None:
        self.match_evaluations = MemoryMatchEvaluationRepository()
        self.commit_count = 0
        self.rollback_count = 0
        self._snapshot: dict[str, OpportunityMatchEvaluation] = {}

    async def __aenter__(self):
        self._snapshot = self.match_evaluations.evaluations.copy()
        self._committed = False
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        if exc_type is not None or not self._committed:
            self.rollback_count += 1
            self.match_evaluations.evaluations = self._snapshot

    async def commit(self) -> None:
        self.commit_count += 1
        self._committed = True


@pytest.mark.asyncio
async def test_record_use_case_persists_internal_conflict_without_a_decision() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = RecordOpportunityMatchEvaluation(unit_of_work)

    result = await use_case.execute(
        RecordOpportunityMatchEvaluationCommand(
            evaluation=make_result(),
            evaluated_at=NOW,
        )
    )

    assert result.evaluation.status is OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT
    assert result.evaluation.suggested_outcome is MatchOutcome.UNCERTAIN_MATCH
    assert result.already_recorded is False
    assert len(unit_of_work.match_evaluations.evaluations) == 1
    assert unit_of_work.commit_count == 1


@pytest.mark.asyncio
async def test_record_use_case_reuses_same_fingerprint_after_retry() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = RecordOpportunityMatchEvaluation(unit_of_work)
    source_candidate = make_candidate()
    result = make_result(source_candidate)

    first = await use_case.execute(
        RecordOpportunityMatchEvaluationCommand(evaluation=result, evaluated_at=NOW)
    )
    retried = await use_case.execute(
        RecordOpportunityMatchEvaluationCommand(
            evaluation=result,
            evaluated_at=NOW + timedelta(minutes=5),
        )
    )

    assert retried.evaluation.evaluation_id == first.evaluation.evaluation_id
    assert retried.evaluation.fingerprint == first.evaluation.fingerprint
    assert retried.already_recorded is True
    assert unit_of_work.commit_count == 1
    assert len(unit_of_work.match_evaluations.evaluations) == 1


@pytest.mark.asyncio
async def test_record_use_case_can_persist_a_new_evaluation_policy_version() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = RecordOpportunityMatchEvaluation(unit_of_work)
    result = make_result()

    first = await use_case.execute(
        RecordOpportunityMatchEvaluationCommand(evaluation=result, evaluated_at=NOW)
    )
    second = await use_case.execute(
        RecordOpportunityMatchEvaluationCommand(
            evaluation=result,
            evaluated_at=NOW + timedelta(minutes=1),
            evaluation_version="identity-evidence-v2",
        )
    )

    assert first.evaluation.fingerprint != second.evaluation.fingerprint
    assert len(unit_of_work.match_evaluations.evaluations) == 2


@pytest.mark.asyncio
async def test_record_use_case_rejects_naive_evaluation_time_without_persisting() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    use_case = RecordOpportunityMatchEvaluation(unit_of_work)

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        await use_case.execute(
            RecordOpportunityMatchEvaluationCommand(
                evaluation=make_result(),
                evaluated_at=datetime(2026, 12, 25, 21, 0),
            )
        )

    assert unit_of_work.match_evaluations.evaluations == {}
    assert unit_of_work.commit_count == 0
