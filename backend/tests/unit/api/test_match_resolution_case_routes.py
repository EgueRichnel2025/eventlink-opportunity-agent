"""HTTP tests for the owner-only read endpoint for waiting match-resolution cases."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Self

import httpx
import pytest
from fastapi import FastAPI

from opportunity_agent.api.v1.admin import match_resolution_cases_router
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import InvalidAccessToken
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


def make_actor(subject: str = OWNER_SUBJECT) -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject=subject,
        authenticated_at=datetime.now(UTC),
        authentication_method="test-verifier",
    )


class StubAccessTokenVerifier:
    async def verify(self, token: str) -> AuthenticatedActor:
        if token == "owner-token":
            return make_actor()
        if token == "non-owner-token":
            return make_actor("ordinary-user")
        raise InvalidAccessToken()


class MemoryResolutionCaseRepository:
    def __init__(self, cases: tuple[OpportunityMatchResolutionCase, ...]) -> None:
        self.cases = cases

    async def list_waiting_for_evidence(self, *, limit: int, offset: int = 0):
        return self.cases[offset : offset + limit]

    async def count_waiting_for_evidence(self) -> int:
        return len(self.cases)


class MemoryUnitOfWork:
    def __init__(self, cases: tuple[OpportunityMatchResolutionCase, ...]) -> None:
        self.match_resolution_cases = MemoryResolutionCaseRepository(cases)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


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


def create_app(*, configure_service: bool = True) -> FastAPI:
    app = FastAPI()
    app.include_router(match_resolution_cases_router)
    app.state.access_token_verifier = StubAccessTokenVerifier()
    if configure_service:
        service = ListWaitingMatchResolutionCases(
            MemoryUnitOfWork((make_case(), make_case())),
            ProjectOwnerSourceGovernanceAuthorizer(OWNER_ISSUER, OWNER_SUBJECT),
        )
        app.state.match_resolution_case_list_service = service
    return app


async def request(
    app: FastAPI,
    *,
    token: str = "owner-token",
    path: str = "/api/v1/admin/match-resolution-cases/waiting?limit=1",
) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        return await client.get(path, headers={"Authorization": f"Bearer {token}"})


@pytest.mark.asyncio
async def test_owner_can_read_a_paginated_waiting_case_with_evidence_references() -> None:
    response = await request(create_app())

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_count"] == 2
    assert payload["limit"] == 1
    assert payload["offset"] == 0
    assert len(payload["items"]) == 1
    case = payload["items"][0]
    assert case["status"] == "waiting_for_evidence"
    assert case["evaluation_status"] == "internal_conflict"
    assert len(case["basis"]) == 1
    assert len(case["basis"][0]["assertion_ids"]) == 1


@pytest.mark.asyncio
async def test_non_owner_cannot_read_waiting_cases() -> None:
    response = await request(create_app(), token="non-owner-token")

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_missing_service_fails_closed() -> None:
    response = await request(create_app(configure_service=False))

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_invalid_page_size_is_rejected_by_http_contract() -> None:
    response = await request(
        create_app(),
        path="/api/v1/admin/match-resolution-cases/waiting?limit=101",
    )

    assert response.status_code == 422
