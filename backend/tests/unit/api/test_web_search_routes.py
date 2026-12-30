"""HTTP contract tests for authenticated, governed transient Web search."""

from datetime import UTC, datetime
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI

from opportunity_agent.api.v1.web_search import router as web_search_router
from opportunity_agent.application.contracts.web_search import (
    WebSearchHit,
    WebSearchResponse,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceUsageDenied,
    WebSearchProviderFailure,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    UsageDenialReason,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)

SOURCE_ID = EntityId(UUID("01a29233-74a7-7608-9f93-3483853fa4d5"))
ISSUER = "https://identity.example.test/realms/eventlink"


class FakeSearchWeb:
    def __init__(self) -> None:
        self.calls = []
        self.failure: Exception | None = None

    async def execute(self, *, source_id, request, purpose="opportunity_discovery"):
        self.calls.append((source_id, request, purpose))
        if self.failure is not None:
            raise self.failure
        return WebSearchResponse(
            source_id=source_id,
            provider_id="tavily-search-v1",
            query=request.query,
            retrieved_at=datetime.now(UTC),
            results=(
                WebSearchHit(
                    title="Scholarship lead",
                    url="https://provider.example/scholarship",
                    content="Unverified result snippet.",
                    score=0.94,
                    published_date="2027-01-15",
                ),
            ),
            credits_used=1,
        )


def make_app() -> tuple[FastAPI, FakeSearchWeb]:
    app = FastAPI()
    app.include_router(web_search_router)
    app.state.opportunity_catalog_service_token = None
    service = FakeSearchWeb()
    app.state.search_web_service = service
    return app, service


async def send_request(
    app: FastAPI,
    *,
    body: dict[str, object] | None = None,
    token: str | None = "valid-token",
) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
        return await client.post(
            "/api/v1/search/web",
            headers=headers,
            json=(
                body
                if body is not None
                else {
                    "source_id": str(SOURCE_ID),
                    "query": "AI scholarships for African students",
                    "max_results": 10,
                    "topic": "general",
                }
            ),
        )


@pytest.mark.asyncio
async def test_authenticated_search_returns_transient_unverified_results() -> None:
    app, service = make_app()
    response = await send_request(app)

    assert response.status_code == 200
    payload = response.json()
    assert payload["provider_id"] == "tavily-search-v1"
    assert payload["persisted"] is False
    assert payload["results_are_verified_opportunities"] is False
    assert payload["credits_used"] == 1
    assert payload["results"][0]["url"] == "https://provider.example/scholarship"
    assert len(service.calls) == 1
    assert service.calls[0][0] == SOURCE_ID


@pytest.mark.asyncio
async def test_search_requires_the_shared_service_token_when_configured() -> None:
    app, service = make_app()
    app.state.opportunity_catalog_service_token = "test-service-token-which-is-long-enough-32"
    response = await send_request(app, token=None)
    assert response.status_code == 401
    assert service.calls == []

    response = await send_request(
        app,
        token="test-service-token-which-is-long-enough-32",
    )
    assert response.status_code == 200
    assert len(service.calls) == 1


@pytest.mark.asyncio
async def test_search_rejects_unknown_or_unconfigured_provider() -> None:
    app, service = make_app()
    service.failure = ApplicationResourceNotFound("WebSearchProvider", str(SOURCE_ID))
    response = await send_request(app)
    assert response.status_code == 404
    assert "not configured" in response.json()["detail"]


@pytest.mark.asyncio
async def test_search_denies_source_before_returning_results_when_governance_fails() -> None:
    app, service = make_app()
    service.failure = SourceUsageDenied(str(SOURCE_ID), UsageDenialReason.GOVERNANCE_NOT_APPROVED)
    response = await send_request(app)
    assert response.status_code == 403
    assert "not currently authorized" in response.json()["detail"]


@pytest.mark.asyncio
async def test_search_maps_rate_limits_and_authentication_failures() -> None:
    app, service = make_app()
    service.failure = WebSearchProviderFailure(
        code="TAVILY_RATE_LIMITED",
        operational_status=OperationalStatus.RATE_LIMITED,
    )
    response = await send_request(app)
    assert response.status_code == 429

    service.failure = WebSearchProviderFailure(
        code="TAVILY_AUTH_REQUIRED",
        operational_status=OperationalStatus.AUTH_REQUIRED,
    )
    response = await send_request(app)
    assert response.status_code == 503


@pytest.mark.asyncio
async def test_search_validates_request_and_rejects_unknown_fields() -> None:
    app, service = make_app()
    response = await send_request(app, body={"source_id": str(SOURCE_ID), "query": "   "})
    assert response.status_code == 422
    assert service.calls == []

    response = await send_request(
        app,
        body={
            "source_id": str(SOURCE_ID),
            "query": "valid",
            "unexpected": "not accepted",
        },
    )
    assert response.status_code == 422
    assert service.calls == []
