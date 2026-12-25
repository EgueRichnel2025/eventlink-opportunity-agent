"""Application boundary tests for autonomous match-resolution case synchronization."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from opportunity_agent.application.contracts.commands.sync_match_resolution_case import (
    SynchronizeOpportunityMatchResolutionCaseCommand,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    SynchronizeOpportunityMatchResolutionCase,
)
from opportunity_agent.domain.matching import (
    CandidateRetrievalMethod,
    MatchBasis,
    MatchCandidate,
    MatchCriterion,
    MatchOutcome,
    OpportunityMatchEvaluation,
    OpportunityMatchEvaluationStatus,
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 25, 22, 45, tzinfo=UTC)


def make_evaluation(
    status: OpportunityMatchEvaluationStatus = OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
) -> OpportunityMatchEvaluation:
    candidate = MatchCandidate(
        source_item_id=new_entity_id(),
        source_item_version=1,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(2),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="application-resolution-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.8"),
    )
    if status in {
        OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        OpportunityMatchEvaluationStatus.UNCERTAIN,
    }:
        outcome = MatchOutcome.UNCERTAIN_MATCH
        basis = (
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=(new_entity_id(),),
                explanation="The source assertions do not establish identity.",
            ),
        )
    elif status is OpportunityMatchEvaluationStatus.DECISIVE_SAME:
        outcome = MatchOutcome.SAME_OPPORTUNITY
        basis = (
            MatchBasis(
                criterion=MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
                assertion_ids=(new_entity_id(),),
                explanation="The trusted event identifier matches.",
            ),
        )
    else:
        outcome = None
        basis = ()
    return OpportunityMatchEvaluation.create(
        candidate=candidate,
        status=status,
        suggested_outcome=outcome,
        basis=basis,
        rationale=f"Evaluation: {status.value}",
        compared_source_item_count=1,
        evaluated_at=NOW,
    )


class MemoryResolutionCaseRepository:
    def __init__(self) -> None:
        self.calls = []
        self.result = None

    async def synchronize(self, evaluation, *, occurred_at, closure_rationale):
        self.calls.append((evaluation, occurred_at, closure_rationale))
        return self.result

    async def list_waiting_for_evidence(self, *, limit):
        return ()


class MemoryMatchingUnitOfWork:
    def __init__(self) -> None:
        self.match_resolution_cases = MemoryResolutionCaseRepository()
        self.commit_count = 0
        self.rollback_count = 0
        self._committed = False

    async def __aenter__(self):
        self._committed = False
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        if exc_type is not None or not self._committed:
            self.rollback_count += 1

    async def commit(self):
        self.commit_count += 1
        self._committed = True


@pytest.mark.asyncio
async def test_use_case_synchronizes_unresolved_evaluation_and_commits() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    evaluation = make_evaluation()
    case = OpportunityMatchResolutionCase.open(evaluation, at=NOW)
    unit_of_work.match_resolution_cases.result = case

    result = await SynchronizeOpportunityMatchResolutionCase(unit_of_work).execute(
        SynchronizeOpportunityMatchResolutionCaseCommand(
            evaluation=evaluation,
            occurred_at=NOW,
        )
    )

    assert result.case is case
    assert unit_of_work.match_resolution_cases.calls == [(evaluation, NOW, evaluation.rationale)]
    assert unit_of_work.commit_count == 1
    assert unit_of_work.rollback_count == 0


@pytest.mark.asyncio
async def test_use_case_forwards_explicit_closure_rationale() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    evaluation = make_evaluation(OpportunityMatchEvaluationStatus.DECISIVE_SAME)
    closure_rationale = "The matching decision was persisted with official identifier proof."

    await SynchronizeOpportunityMatchResolutionCase(unit_of_work).execute(
        SynchronizeOpportunityMatchResolutionCaseCommand(
            evaluation=evaluation,
            occurred_at=NOW,
            closure_rationale=closure_rationale,
        )
    )

    assert unit_of_work.match_resolution_cases.calls[0][2] == closure_rationale


@pytest.mark.asyncio
async def test_use_case_returns_none_when_evaluation_does_not_require_a_case() -> None:
    unit_of_work = MemoryMatchingUnitOfWork()
    evaluation = make_evaluation(OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE)

    result = await SynchronizeOpportunityMatchResolutionCase(unit_of_work).execute(
        SynchronizeOpportunityMatchResolutionCaseCommand(
            evaluation=evaluation,
            occurred_at=NOW,
        )
    )

    assert result.case is None
    assert unit_of_work.commit_count == 1
