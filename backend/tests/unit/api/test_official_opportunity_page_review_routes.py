"""HTTP contract tests for owner-only official opportunity page review."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr

from opportunity_agent.api.v1.admin import official_opportunity_page_review_router
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import (
    InvalidAccessToken,
    SourceGovernancePermissionDenied,
)
from opportunity_agent.configuration import (
    OfficialOpportunityProviderSettings,
    OfficialOpportunityReviewSettings,
    RssFeedSourceSettings,
    SourceConnectorSettings,
)
from opportunity_agent.domain.official_verification.entities import OfficialOpportunityPageReview

OWNER_ISSUER = "https://identity.example.test"
OWNER_SUBJECT = "project-owner-01"
PROVIDER_ID = UUID("00000000-0000-7000-8000-000000000101")
RSS_ID = UUID("00000000-0000-7000-8000-000000000102")
ITEM_ID = UUID("00000000-0000-7000-8000-000000000103")
NOW = datetime(2026, 12, 24, 8, 30, tzinfo=UTC)


def make_actor(subject: str = OWNER_SUBJECT) -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject=subject,
        authenticated_at=NOW,
        authentication_method="test-jwks-verifier",
    )


class StubAccessTokenVerifier:
    async def verify(self, token: str) -> AuthenticatedActor:
        if token == "owner-token":
            return make_actor()
        if token == "non-owner-token":
            return make_actor("ordinary-user-99")
        raise InvalidAccessToken()


class FakeReviewService:
    def __init__(self) -> None:
        self.command = None
        self.execute_calls = 0
        self.error: Exception | None = None
        self.result = SimpleNamespace(
            review=OfficialOpportunityPageReview.create(
                official_source_id=PROVIDER_ID,
                rss_source_id=RSS_ID,
                source_item_id=ITEM_ID,
                source_item_version=2,
                requested_url="https://provider.example.test/opportunities/research-fellowship",
                expected_hostname="provider.example.test",
                final_url="https://provider.example.test/opportunities/research-fellowship",
                fetched_at=NOW - timedelta(minutes=1),
                reviewed_at=NOW,
                http_status=200,
                content_type="text/html",
                bytes_received=4096,
                official_analyzer_version="official-provider-labelled-facts-v1",
                rss_analyzer_version="rss-labelled-metadata-v1",
                rss_prompt_version="not_applicable_deterministic_extractor",
                rss_schema_version="rss-opportunity-assertions-v1",
                official_assessments=(),
                comparisons=(),
            ),
            comparisons=(),
        )

    async def execute(self, command):
        self.command = command
        self.execute_calls += 1
        if self.error is not None:
            raise self.error
        return self.result


def create_app() -> tuple[FastAPI, FakeReviewService]:
    app = FastAPI()
    service = FakeReviewService()
    app.state.access_token_verifier = StubAccessTokenVerifier()
    app.state.official_opportunity_page_review_service = service
    app.state.official_opportunity_review_settings = OfficialOpportunityReviewSettings(
        providers=(
            OfficialOpportunityProviderSettings(
                source_id=PROVIDER_ID,
                hostname="provider.example.test",
            ),
        )
    )
    app.state.source_connector_settings = SourceConnectorSettings(
        rss_feeds=(
            RssFeedSourceSettings(
                source_id=RSS_ID,
                feed_url=SecretStr("https://feeds.example.test/opportunities.xml"),
                content_type="application/rss+xml",
            ),
        )
    )
    app.include_router(official_opportunity_page_review_router)
    return app, service


def request_body() -> dict[str, object]:
    return {
        "rss_source_id": str(RSS_ID),
        "source_item_id": str(ITEM_ID),
        "source_item_version": 2,
        "provider_page_url": "https://provider.example.test/opportunities/research-fellowship",
    }


@pytest.mark.asyncio
async def test_owner_route_resolves_provider_and_rss_scopes_from_server_configuration() -> None:
    app, service = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/admin/opportunity-page-reviews",
            headers={"Authorization": "Bearer owner-token"},
            json=request_body(),
        )

    assert response.status_code == 201
    payload = response.json()
    assert payload["review_id"]
    assert payload["official_source_id"] == str(PROVIDER_ID)
    assert payload["rss_source_id"] == str(RSS_ID)
    assert payload["source_item_id"] == str(ITEM_ID)
    assert payload["source_item_version"] == 2
    assert payload["provider_page_url"] == request_body()["provider_page_url"]
    assert service.execute_calls == 1
    assert service.command.actor.subject == OWNER_SUBJECT
    assert service.command.official_source_id == PROVIDER_ID
    assert service.command.official_expected_hostname == "provider.example.test"
    assert service.command.official_purpose == "opportunity_official_provider_verification"
    assert service.command.rss_source_id == RSS_ID
    assert service.command.rss_content_type == "application/rss+xml"
    assert service.command.rss_purpose == "opportunity_discovery"
    assert service.command.rss_analyzer_version == "rss-labelled-metadata-v1"


@pytest.mark.asyncio
async def test_route_requires_bearer_authentication() -> None:
    app, service = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/admin/opportunity-page-reviews",
            json=request_body(),
        )

    assert response.status_code == 401
    assert service.execute_calls == 0


@pytest.mark.asyncio
async def test_unknown_provider_hostname_is_rejected_before_service_invocation() -> None:
    app, service = create_app()
    body = request_body()
    body["provider_page_url"] = "https://unlisted.example.test/opportunity"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/admin/opportunity-page-reviews",
            headers={"Authorization": "Bearer owner-token"},
            json=body,
        )

    assert response.status_code == 422
    assert service.execute_calls == 0


@pytest.mark.asyncio
async def test_unconfigured_rss_source_is_rejected_before_service_invocation() -> None:
    app, service = create_app()
    body = request_body()
    body["rss_source_id"] = str(uuid4())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/admin/opportunity-page-reviews",
            headers={"Authorization": "Bearer owner-token"},
            json=body,
        )

    assert response.status_code == 422
    assert service.execute_calls == 0


@pytest.mark.asyncio
async def test_client_cannot_override_source_identity_hostname_or_governance_scope() -> None:
    app, service = create_app()
    body = request_body()
    body["official_source_id"] = str(uuid4())
    body["official_expected_hostname"] = "attacker.example"
    body["rss_content_type"] = "text/html"
    body["official_purpose"] = "display"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/admin/opportunity-page-reviews",
            headers={"Authorization": "Bearer owner-token"},
            json=body,
        )

    assert response.status_code == 422
    assert service.execute_calls == 0


@pytest.mark.asyncio
async def test_governance_denial_is_exposed_as_generic_forbidden_response() -> None:
    app, service = create_app()
    service.error = SourceGovernancePermissionDenied(
        permission=SourceGovernancePermission.REVIEW_OFFICIAL_OPPORTUNITY_PAGE,
        reason="ACTOR_IS_NOT_PROJECT_OWNER",
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/admin/opportunity-page-reviews",
            headers={"Authorization": "Bearer owner-token"},
            json=request_body(),
        )

    assert response.status_code == 403
    assert "project-owner" not in response.text
    assert "ACTOR_IS_NOT_PROJECT_OWNER" not in response.text
