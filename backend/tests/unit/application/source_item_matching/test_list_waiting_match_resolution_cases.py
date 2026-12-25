"""Tests for the owner-authorized unresolved identity case queue."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Self

import pytest

from opportunity_agent.application.contracts.queries.list_waiting_match_resolution_cases import (
    ListWaitingMatchResolutionCasesQuery,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import SourceGovernancePermissionDenied
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.source_item_matching import (
    ListWaitingMatchResolutionCases,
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

OWNER_ISSUER = "https://identity.example.test"
OWNER_SUBJECT = "project-owner"
NOW = datetime(2026, 12, 25, 21, 0, tzinfo=UTC)


def actor(subject: str = OWNER_SUBJECT) -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject=subject,
        authenticated_at=NOW,
        authentication_method="unit-test",
    )


def make_case() -> OpportunityMatchResolutionCase:
    candidate = MatchCandidate(
        source_item_id=new_entity_id(),
        source_item_version=2,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(4),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="candidate-v1",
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
                explanation="An official identity field is contradictory.",
            ),
        ),
        rationale="Conflicting identity values remain unresolved.",
        compared_source_item_count=2,
        evaluated_at=NOW,
    )
    return OpportunityMatchResolutionCase.open(evaluation, at=NOW)


class MemoryResolutionCaseRepository:
    def __init__(self, cases: tuple[OpportunityMatchResolutionCase, ...]) -> None:
        self.cases = cases
        self.list_calls: list[tuple[int, int]] = []
        self.count_calls = 0

    async def list_waiting_for_evidence(self, *, limit: int, offset: int = 0):
        self.list_calls.append((limit, offset))
        return self.cases[offset : offset + limit]

    async def count_waiting_for_evidence(self) -> int:
        self.count_calls += 1
        return len(self.cases)


class MemoryUnitOfWork:
    def __init__(self, cases: tuple[OpportunityMatchResolutionCase, ...]) -> None:
        self.match_resolution_cases = MemoryResolutionCaseRepository(cases)
        self.entered = False

    async def __aenter__(self) -> Self:
        self.entered = True
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


def authorizer() -> ProjectOwnerSourceGovernanceAuthorizer:
    return ProjectOwnerSourceGovernanceAuthorizer(OWNER_ISSUER, OWNER_SUBJECT)


@pytest.mark.asyncio
async def test_owner_can_list_waiting_cases_with_total_count_and_pagination() -> None:
    cases = (make_case(), make_case(), make_case())
    unit_of_work = MemoryUnitOfWork(cases)
    service = ListWaitingMatchResolutionCases(unit_of_work, authorizer())

    result = await service.execute(
        ListWaitingMatchResolutionCasesQuery(limit=2, offset=1),
        actor=actor(),
    )

    assert result.cases == cases[1:]
    assert result.total_count == 3
    assert result.limit == 2
    assert result.offset == 1
    assert unit_of_work.match_resolution_cases.list_calls == [(2, 1)]
    assert unit_of_work.match_resolution_cases.count_calls == 1


@pytest.mark.asyncio
async def test_non_owner_is_rejected_before_opening_matching_transaction() -> None:
    unit_of_work = MemoryUnitOfWork((make_case(),))
    service = ListWaitingMatchResolutionCases(unit_of_work, authorizer())

    with pytest.raises(SourceGovernancePermissionDenied) as error:
        await service.execute(ListWaitingMatchResolutionCasesQuery(), actor=actor("other-user"))

    assert error.value.reason == "ACTOR_IS_NOT_PROJECT_OWNER"
    assert unit_of_work.entered is False


def test_resolution_case_query_rejects_out_of_range_pages() -> None:
    with pytest.raises(ValueError, match="page size"):
        ListWaitingMatchResolutionCasesQuery(limit=101)
    with pytest.raises(ValueError, match="offset"):
        ListWaitingMatchResolutionCasesQuery(offset=10_001)
