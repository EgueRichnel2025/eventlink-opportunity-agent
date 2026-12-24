"""HTTP tests for owner-only page-verification history and review actions."""

from datetime import UTC, datetime
from typing import Self

import httpx
import pytest
from fastapi import FastAPI

from opportunity_agent.api.v1.admin import opportunity_page_verification_router
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import InvalidAccessToken
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.page_verification import (
    ManageOpportunityPageVerifications,
)
from opportunity_agent.domain.opportunities.entities.page_verification import (
    OpportunityPageVerification,
    PageInspectionStatus,
)
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id

OWNER_ISSUER = "https://identity.example.test/realms/eventlink"
OWNER_SUBJECT = "page-review-owner"
NON_OWNER_SUBJECT = "ordinary-user"
NOW = datetime(2026, 12, 24, 17, 0, tzinfo=UTC)


def make_actor(subject: str = OWNER_SUBJECT) -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject=subject,
        authenticated_at=NOW,
        authentication_method="test-jwks-verifier",
    )


class StubAccessTokenVerifier:
    """Map opaque test bearer tokens to verifier-produced actors."""

    async def verify(self, token: str) -> AuthenticatedActor:
        if token == "owner-token":
            return make_actor()
        if token == "non-owner-token":
            return make_actor(NON_OWNER_SUBJECT)
        raise InvalidAccessToken()


class MemoryPageVerificationRepository:
    """Append-only store for page observations and review audit entries."""

    def __init__(self) -> None:
        self.verifications: dict[EntityId, OpportunityPageVerification] = {}
        self.decisions: list[object] = []

    async def add_verification(self, verification: OpportunityPageVerification) -> None:
        self.verifications[verification.verification_id] = verification

    async def get_verification(self, verification_id: EntityId):
        return self.verifications.get(verification_id)

    async def add_review_decision(self, decision) -> None:
        self.decisions.append(decision)

    async def get_latest_review_decision(self, verification_id: EntityId):
        matches = [item for item in self.decisions if item.verification_id == verification_id]
        return matches[-1] if matches else None

    async def list_for_opportunity(
        self,
        opportunity_id: EntityId,
        *,
        limit: int,
        offset: int,
    ):
        items = [
            item for item in self.verifications.values() if item.opportunity_id == opportunity_id
        ]
        return tuple(items[offset : offset + limit])


class MemoryUnitOfWork:
    """Minimal catalog unit of work used by HTTP route tests."""

    def __init__(self) -> None:
        self.page_verifications = MemoryPageVerificationRepository()
        self.commits = 0

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None

    async def commit(self) -> None:
        self.commits += 1


def make_app(*, include_service: bool = True):
    app = FastAPI()
    app.include_router(opportunity_page_verification_router)
    app.state.access_token_verifier = StubAccessTokenVerifier()
    unit_of_work = MemoryUnitOfWork() if include_service else None
    if unit_of_work is not None:
        app.state.opportunity_page_verification_service = ManageOpportunityPageVerifications(
            unit_of_work,
            ProjectOwnerSourceGovernanceAuthorizer(
                owner_issuer=OWNER_ISSUER,
                owner_subject=OWNER_SUBJECT,
            ),
        )
    return app, unit_of_work


async def request(
    app: FastAPI,
    method: str,
    path: str,
    *,
    token: str = "owner-token",
    body: dict[str, object] | None = None,
) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        return await client.request(
            method,
            path,
            headers={"Authorization": f"Bearer {token}"},
            json=body,
        )


def make_observation(
    *,
    opportunity_id: EntityId,
    status: PageInspectionStatus = PageInspectionStatus.UNCONFIRMED,
) -> OpportunityPageVerification:
    success = status is PageInspectionStatus.UNCONFIRMED
    return OpportunityPageVerification.create(
        opportunity_id=opportunity_id,
        opportunity_version=3,
        requested_url="https://funder.example/apply",
        destination_host="funder.example",
        operator_source_id=new_entity_id() if success else None,
        page_source_item_id=new_entity_id() if success else None,
        page_source_item_version=1 if success else None,
        status=status,
        status_reason="FETCH_SUCCEEDED_REQUIRES_HUMAN_REVIEW"
        if success
        else "NO_APPROVED_OPERATOR_SOURCE",
        observed_at=NOW,
    )


@pytest.mark.asyncio
async def test_owner_can_list_page_verification_and_record_human_confirmation() -> None:
    app, unit_of_work = make_app()
    assert unit_of_work is not None
    opportunity_id = new_entity_id()
    observation = make_observation(opportunity_id=opportunity_id)
    await unit_of_work.page_verifications.add_verification(observation)

    listed = await request(
        app,
        "GET",
        f"/api/v1/admin/opportunities/{opportunity_id}/page-verifications",
    )
    assert listed.status_code == 200
    body = listed.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["status"] == "UNCONFIRMED"
    assert body["items"][0]["latest_review_decision"] is None

    reviewed = await request(
        app,
        "POST",
        f"/api/v1/admin/page-verifications/{observation.verification_id}/review",
        body={
            "decision": "CONFIRMED",
            "rationale": "The page was cross-checked against the funder's official call.",
        },
    )
    assert reviewed.status_code == 201
    review_body = reviewed.json()
    assert review_body["decision"] == "CONFIRMED"
    assert review_body["reviewer_reference"] == make_actor().audit_reference

    refreshed = await request(
        app,
        "GET",
        f"/api/v1/admin/opportunities/{opportunity_id}/page-verifications",
    )
    assert refreshed.status_code == 200
    latest = refreshed.json()["items"][0]["latest_review_decision"]
    assert latest["decision"] == "CONFIRMED"


@pytest.mark.asyncio
async def test_non_owner_cannot_list_or_review_page_verifications() -> None:
    app, unit_of_work = make_app()
    assert unit_of_work is not None
    opportunity_id = new_entity_id()
    observation = make_observation(opportunity_id=opportunity_id)
    await unit_of_work.page_verifications.add_verification(observation)

    listed = await request(
        app,
        "GET",
        f"/api/v1/admin/opportunities/{opportunity_id}/page-verifications",
        token="non-owner-token",
    )
    reviewed = await request(
        app,
        "POST",
        f"/api/v1/admin/page-verifications/{observation.verification_id}/review",
        token="non-owner-token",
        body={"decision": "CONFIRMED", "rationale": "An unauthorized review attempt."},
    )

    assert listed.status_code == 403
    assert reviewed.status_code == 403
    assert unit_of_work.page_verifications.decisions == []


@pytest.mark.asyncio
async def test_inaccessible_observation_cannot_be_confirmed_over_http() -> None:
    app, unit_of_work = make_app()
    assert unit_of_work is not None
    observation = make_observation(
        opportunity_id=new_entity_id(),
        status=PageInspectionStatus.INACCESSIBLE,
    )
    await unit_of_work.page_verifications.add_verification(observation)

    response = await request(
        app,
        "POST",
        f"/api/v1/admin/page-verifications/{observation.verification_id}/review",
        body={"decision": "CONFIRMED", "rationale": "Attempted review of inaccessible page."},
    )

    assert response.status_code == 409
    assert unit_of_work.page_verifications.decisions == []


@pytest.mark.asyncio
async def test_page_verification_routes_fail_closed_without_bootstrapped_service() -> None:
    app, _unit_of_work = make_app(include_service=False)

    response = await request(
        app,
        "GET",
        f"/api/v1/admin/opportunities/{new_entity_id()}/page-verifications",
    )

    assert response.status_code == 503
