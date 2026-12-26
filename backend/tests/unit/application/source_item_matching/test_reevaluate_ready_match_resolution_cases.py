"""Tests for bounded evidence-triggered matching case re-evaluation."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from opportunity_agent.application.contracts.commands import (
    ReevaluateReadyMatchResolutionCasesCommand,
)
from opportunity_agent.application.contracts.results.opportunity_match_evaluation_results import (
    EvaluateOpportunityMatchCandidateResult,
    OpportunityMatchEvaluationStatus,
)
from opportunity_agent.application.use_cases.source_item_matching import (
    ReevaluateReadyMatchResolutionCases,
)
from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)
from opportunity_agent.domain.matching.entities.opportunity_match_resolution_case import (
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.matching.value_objects.candidate_retrieval_method import (
    CandidateRetrievalMethod,
)
from opportunity_agent.domain.matching.value_objects.match_candidate import MatchCandidate
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.matching.value_objects.match_resolution_case_status import (
    MatchResolutionCaseStatus,
)
from opportunity_agent.domain.matching.value_objects.opportunity_match_evaluation_status import (
    OpportunityMatchEvaluationStatus as DomainEvaluationStatus,
)
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime.now(UTC) - timedelta(minutes=5)


def candidate_and_source() -> tuple[MatchCandidate, CanonicalOpportunity]:
    source_item_id = new_entity_id()
    candidate = MatchCandidate(
        source_item_id=source_item_id,
        source_item_version=2,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(1),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="canonical-title-trigram-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.82"),
    )
    source = CanonicalOpportunity.create(
        title="Research Fellowship",
        category="FELLOWSHIP",
        source_item_ids=frozenset({source_item_id}),
        at=NOW,
        organizer="Example Foundation",
    )
    return candidate, source


def make_result(
    candidate: MatchCandidate,
    status: OpportunityMatchEvaluationStatus,
) -> EvaluateOpportunityMatchCandidateResult:
    if status is OpportunityMatchEvaluationStatus.UNCERTAIN:
        outcome = MatchOutcome.UNCERTAIN_MATCH
        criterion = MatchCriterion.UNRESOLVED_IDENTITY
    elif status is OpportunityMatchEvaluationStatus.DECISIVE_SAME:
        outcome = MatchOutcome.SAME_OPPORTUNITY
        criterion = MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER
    elif status is OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT:
        outcome = MatchOutcome.DISTINCT_OPPORTUNITY
        criterion = MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS
    else:
        raise AssertionError(f"Unsupported fixture status: {status}")
    basis = (
        MatchBasis(
            criterion=criterion,
            assertion_ids=(new_entity_id(),),
            explanation=f"Fixture basis: {criterion.value}",
        ),
    )
    rationale = f"Fixture evaluation: {status.value}"
    return EvaluateOpportunityMatchCandidateResult(
        candidate=candidate,
        status=status,
        suggested_outcome=outcome,
        basis=basis,
        rationale=rationale,
        compared_source_item_count=2,
    )


def make_ready_case(candidate: MatchCandidate) -> OpportunityMatchResolutionCase:
    initial = OpportunityMatchEvaluation.create(
        candidate=candidate,
        status=DomainEvaluationStatus.UNCERTAIN,
        suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=(
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=(new_entity_id(),),
                explanation="The identity evidence remains inconclusive.",
            ),
        ),
        rationale="Initial uncertain evaluation.",
        compared_source_item_count=2,
        evaluated_at=NOW,
    )
    waiting = OpportunityMatchResolutionCase.open(initial, at=NOW)
    return waiting.wake_for_relevant_evidence(
        evidence_changed_at=NOW + timedelta(seconds=1),
        at=NOW + timedelta(seconds=2),
    )


class MemoryState:
    def __init__(self, case: OpportunityMatchResolutionCase) -> None:
        self.case = case
        self.evaluations: dict[str, OpportunityMatchEvaluation] = {}
        self.decisions = []
        self.block_decision = False
        self.sync_calls = []


class MemoryCases:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    async def list_ready_for_reevaluation(self, *, limit: int):
        if self.state.case.status is not MatchResolutionCaseStatus.READY_FOR_REEVALUATION:
            return ()
        return (self.state.case,)[:limit]

    async def defer_reevaluation(self, case_id, *, at):
        if self.state.case.case_id != case_id:
            return None
        self.state.case = self.state.case.defer_reevaluation(at=at)
        return self.state.case

    async def synchronize(self, evaluation, *, occurred_at, closure_rationale):
        self.state.sync_calls.append(evaluation)
        current = self.state.case
        if evaluation.status in {
            DomainEvaluationStatus.INTERNAL_CONFLICT,
            DomainEvaluationStatus.UNCERTAIN,
            DomainEvaluationStatus.INSUFFICIENT_EVIDENCE,
        }:
            updated = current.refresh(evaluation, at=occurred_at)
        elif evaluation.status in {
            DomainEvaluationStatus.DECISIVE_SAME,
            DomainEvaluationStatus.DECISIVE_DISTINCT,
        }:
            updated = current.resolve(
                evaluation,
                at=occurred_at,
                rationale=closure_rationale,
            )
        else:
            updated = current.supersede(
                evaluation,
                at=occurred_at,
                rationale=closure_rationale,
            )
        self.state.case = updated
        return updated


class MemoryEvaluations:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    async def find_by_fingerprint(self, fingerprint: str):
        return self.state.evaluations.get(fingerprint)

    async def add_if_absent(self, evaluation):
        if evaluation.fingerprint in self.state.evaluations:
            return False
        self.state.evaluations[evaluation.fingerprint] = evaluation
        return True


class MemoryDecisions:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    async def find_equivalent(self, *args):
        if self.state.block_decision:
            raise InvariantViolation(
                "MATCH_BLOCKED_BY_CANNOT_LINK_CONSTRAINT",
                "The active separation constraint blocks this outcome.",
            )
        return None

    async def add(self, decision):
        self.state.decisions.append(decision)


class MemoryConstraints:
    async def list_active_for_pair(self, *args):
        return ()


class MemoryMatchingUnitOfWork:
    def __init__(self, state: MemoryState) -> None:
        self.match_resolution_cases = MemoryCases(state)
        self.match_evaluations = MemoryEvaluations(state)
        self.match_decisions = MemoryDecisions(state)
        self.cannot_link_constraints = MemoryConstraints()
        self.commit_count = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None

    async def commit(self):
        self.commit_count += 1


class MemoryCatalogUnitOfWork:
    def __init__(self, opportunities) -> None:
        self.opportunities = SimpleNamespace(
            list_current_for_source_item=AsyncMock(return_value=tuple(opportunities))
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return None


class MemoryEvaluator:
    def __init__(self, result) -> None:
        self.result = result
        self.calls = []

    async def execute(self, command):
        self.calls.append(command)
        return self.result


def build_service(case, source_opportunities, evaluation_result=None, *, blocked=False):
    state = MemoryState(case)
    state.block_decision = blocked
    evaluator = MemoryEvaluator(evaluation_result)
    service = ReevaluateReadyMatchResolutionCases(
        matching_unit_of_work_factory=lambda: MemoryMatchingUnitOfWork(state),
        catalog_unit_of_work_factory=lambda: MemoryCatalogUnitOfWork(source_opportunities),
        evaluator_factory=lambda: evaluator,
    )
    return service, state, evaluator


@pytest.mark.asyncio
async def test_unresolved_evaluation_returns_ready_case_to_waiting() -> None:
    candidate, source = candidate_and_source()
    case = make_ready_case(candidate)
    evaluator_result = make_result(candidate, OpportunityMatchEvaluationStatus.UNCERTAIN)
    service, state, evaluator = build_service(case, (source,), evaluator_result)

    result = await service.execute(ReevaluateReadyMatchResolutionCasesCommand())

    assert result.ready_case_count == 1
    assert result.processed_case_count == 1
    assert result.waiting_case_count == 1
    assert state.case.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
    assert evaluator.calls[0].candidate.identity_key == candidate.identity_key


@pytest.mark.asyncio
async def test_decisive_same_evaluation_records_decision_then_resolves_case() -> None:
    candidate, source = candidate_and_source()
    case = make_ready_case(candidate)
    evaluator_result = make_result(candidate, OpportunityMatchEvaluationStatus.DECISIVE_SAME)
    service, state, evaluator = build_service(case, (source,), evaluator_result)

    result = await service.execute(ReevaluateReadyMatchResolutionCasesCommand())

    assert result.resolved_case_count == 1
    assert state.case.status is MatchResolutionCaseStatus.RESOLVED
    assert len(state.decisions) == 1
    assert state.decisions[0].outcome is MatchOutcome.SAME_OPPORTUNITY
    assert len(evaluator.calls) == 1


@pytest.mark.asyncio
async def test_missing_current_source_link_supersedes_without_running_evaluator() -> None:
    candidate, _ = candidate_and_source()
    case = make_ready_case(candidate)
    service, state, evaluator = build_service(case, ())

    result = await service.execute(ReevaluateReadyMatchResolutionCasesCommand())

    assert result.superseded_case_count == 1
    assert state.case.status is MatchResolutionCaseStatus.SUPERSEDED
    assert evaluator.calls == []


@pytest.mark.asyncio
async def test_ambiguous_source_canonical_link_is_left_ready() -> None:
    candidate, source = candidate_and_source()
    second_source = CanonicalOpportunity.create(
        title="Another canonical projection",
        category="FELLOWSHIP",
        source_item_ids=source.source_item_ids,
        at=NOW,
        organizer="Another organizer",
    )
    case = make_ready_case(candidate)
    service, state, evaluator = build_service(case, (source, second_source))

    result = await service.execute(ReevaluateReadyMatchResolutionCasesCommand())

    assert result.ambiguous_source_case_count == 1
    assert result.processed_case_count == 0
    assert state.case.status is MatchResolutionCaseStatus.READY_FOR_REEVALUATION
    assert state.case.revision == case.revision + 1
    assert state.case.updated_at > case.updated_at
    assert evaluator.calls == []


@pytest.mark.asyncio
async def test_cannot_link_blocked_decision_does_not_close_ready_case() -> None:
    candidate, source = candidate_and_source()
    case = make_ready_case(candidate)
    evaluator_result = make_result(candidate, OpportunityMatchEvaluationStatus.DECISIVE_SAME)
    service, state, _ = build_service(case, (source,), evaluator_result, blocked=True)

    result = await service.execute(ReevaluateReadyMatchResolutionCasesCommand())

    assert result.blocked_decision_count == 1
    assert result.resolved_case_count == 0
    assert state.case.status is MatchResolutionCaseStatus.READY_FOR_REEVALUATION
    assert state.case.revision == case.revision + 1
    assert state.case.updated_at > case.updated_at
    assert state.sync_calls == []


@pytest.mark.parametrize("limit", [0, -1, 101, True])
def test_ready_case_command_rejects_invalid_batch_bounds(limit) -> None:
    with pytest.raises(ValueError, match="between 1 and 100"):
        ReevaluateReadyMatchResolutionCasesCommand(limit=limit)
