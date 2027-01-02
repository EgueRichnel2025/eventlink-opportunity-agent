"""HTTP contract tests for Akin's governed official-page inspection route."""

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI

from opportunity_agent.api.v1.akin_official_page_inspection import router
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.configuration import (
    OfficialOpportunityProviderSettings,
    OfficialOpportunityReviewSettings,
)
from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.official_verification.entities import (
    OfficialPageFact,
    OfficialPageFactAssessment,
)
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    UsageDenialReason,
)

PROVIDER_ID = UUID("00000000-0000-7000-8000-000000000201")
OBSERVED_AT = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)


class FakeAkinInspectionService:
    def __init__(self, *, reporting_allowed: bool = True) -> None:
        self.calls: list[tuple[str, str]] = []
        self.reporting_allowed = reporting_allowed
        self.failure: Exception | None = None

    async def execute(self, *, source_id, page_url):
        self.calls.append((str(source_id), page_url))
        if self.failure is not None:
            raise self.failure
        page = SimpleNamespace(
            title="Research fellowship",
            description="A funded research programme.",
            final_url=page_url,
            fetched_at=OBSERVED_AT,
        )
        facts = (
            OfficialPageFact(
                field_path="opportunity.organizer",
                value="Research Institute",
                quote="Organized by: Research Institute.",
                source_url=page_url,
                observed_at=OBSERVED_AT,
                locator="body_text",
            ),
        )
        funding_fact = OfficialPageFact(
            field_path="funding.description",
            value=(
                "USD 5,000.50 per month for selected fellows; "
                "full tuition and a monthly living stipend"
            ),
            quote=(
                "Funding: USD 5,000.50 per month for selected fellows; "
                "full tuition and a monthly living stipend."
            ),
            source_url=page_url,
            observed_at=OBSERVED_AT,
            locator="body_text",
        )
        location_fact = OfficialPageFact(
            field_path="opportunity.location",
            value="Godomey, Bénin",
            quote="Lieu : Godomey, Bénin.",
            source_url=page_url,
            observed_at=OBSERVED_AT,
            locator="body_text",
        )
        description_fact = OfficialPageFact(
            field_path="eligibility.description",
            value="Applicants must submit a substantial explanatory statement.",
            quote="Eligibility: Applicants must submit a substantial explanatory statement.",
            source_url=page_url,
            observed_at=OBSERVED_AT,
            locator="body_text",
        )
        assessments = (
            OfficialPageFactAssessment(
                field_path="eligibility.description",
                status=AssertionStatus.EXPLICIT,
                facts=(description_fact,),
            ),
            OfficialPageFactAssessment(
                field_path="opportunity.organizer",
                status=AssertionStatus.EXPLICIT,
                facts=facts,
            ),
            OfficialPageFactAssessment(
                field_path="opportunity.location",
                status=AssertionStatus.EXPLICIT,
                facts=(location_fact,),
            ),
            OfficialPageFactAssessment(
                field_path="funding.description",
                status=AssertionStatus.EXPLICIT,
                facts=(funding_fact,),
            ),
        )
        return page, assessments, self.reporting_allowed


def create_app(*, reporting_allowed: bool = True) -> tuple[FastAPI, FakeAkinInspectionService]:
    app = FastAPI()
    service = FakeAkinInspectionService(reporting_allowed=reporting_allowed)
    app.state.opportunity_catalog_service_token = "internal-service-token"
    app.state.akin_official_page_inspection_service = service
    app.state.official_opportunity_review_settings = OfficialOpportunityReviewSettings(
        providers=(
            OfficialOpportunityProviderSettings(
                source_id=PROVIDER_ID,
                hostname="provider.example.test",
            ),
        )
    )
    app.include_router(router)
    return app, service


@pytest.mark.asyncio
async def test_inspection_requires_internal_service_bearer_before_service_call() -> None:
    app, service = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            json={"page_url": "https://provider.example.test/programme"},
        )

    assert response.status_code == 401
    assert service.calls == []


@pytest.mark.asyncio
async def test_inspection_rejects_unregistered_hostname_without_fetching() -> None:
    app, service = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            headers={"Authorization": "Bearer internal-service-token"},
            json={"page_url": "https://unregistered.example.test/programme"},
        )

    assert response.status_code == 404
    assert service.calls == []


@pytest.mark.asyncio
async def test_inspection_resolves_exact_provider_and_returns_attributed_facts() -> None:
    app, service = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            headers={"Authorization": "Bearer internal-service-token"},
            json={"page_url": "https://provider.example.test/programme"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["provider_source_id"] == str(PROVIDER_ID)
    assert payload["storage_allowed"] is True
    assert payload["reporting_allowed"] is True
    assert "page_title" not in payload
    assert "page_description" not in payload
    assert [field["field_path"] for field in payload["fields"]] == [
        "opportunity.organizer",
        "opportunity.location",
        "funding.description",
    ]
    organizer_fact = payload["fields"][0]["facts"][0]
    assert organizer_fact["value"] == "Research Institute"
    assert "quote" not in organizer_fact
    assert organizer_fact["source_url"] == ("https://provider.example.test/programme")
    location_field = next(
        field for field in payload["fields"] if field["field_path"] == "opportunity.location"
    )
    assert location_field["facts"][0]["value"] == "Godomey, Bénin"
    funding_field = next(
        field for field in payload["fields"] if field["field_path"] == "funding.description"
    )
    assert funding_field["status"] == "explicit"
    assert funding_field["facts"][0]["value"] == (
        "USD 5,000.50 / month; tuition support stated; stipend support stated"
    )
    assert "selected fellows" not in funding_field["facts"][0]["value"]
    assert "quote" not in funding_field["facts"][0]
    assert service.calls == [(str(PROVIDER_ID), "https://provider.example.test/programme")]


@pytest.mark.asyncio
async def test_inspection_withholds_fact_values_when_redistribution_is_not_approved() -> None:
    app, service = create_app(reporting_allowed=False)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            headers={"Authorization": "Bearer internal-service-token"},
            json={"page_url": "https://provider.example.test/programme"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["storage_allowed"] is True
    assert payload["reporting_allowed"] is False
    assert payload["fields"]
    assert any(field["field_path"] == "funding.description" for field in payload["fields"])
    assert all(not field["facts"] for field in payload["fields"])
    assert service.calls == [(str(PROVIDER_ID), "https://provider.example.test/programme")]


@pytest.mark.asyncio
async def test_inspection_rejects_wrong_internal_bearer_before_provider_lookup() -> None:
    app, service = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            headers={"Authorization": "Bearer incorrect-service-token"},
            json={"page_url": "https://provider.example.test/programme"},
        )

    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    assert service.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "page_url",
    [
        "http://provider.example.test/programme",
        "https://user@provider.example.test/programme",
        "https://127.0.0.1/programme",
        "https://localhost/programme",
    ],
)
async def test_inspection_rejects_non_https_credentialed_or_local_urls(page_url: str) -> None:
    app, service = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            headers={"Authorization": "Bearer internal-service-token"},
            json={"page_url": page_url},
        )

    assert response.status_code == 422
    assert service.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "hostname",
    [
        "sub.provider.example.test",
        "provider.example.test.attacker.test",
        "provider-example.test",
    ],
)
async def test_inspection_uses_exact_host_not_suffix_or_lookalike(hostname: str) -> None:
    app, service = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            headers={"Authorization": "Bearer internal-service-token"},
            json={"page_url": f"https://{hostname}/programme"},
        )

    assert response.status_code == 404
    assert service.calls == []


@pytest.mark.asyncio
async def test_inspection_maps_source_governance_denial_to_forbidden() -> None:
    app, service = create_app()
    service.failure = SourceUsageDenied(str(PROVIDER_ID), UsageDenialReason.GOVERNANCE_NOT_APPROVED)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            headers={"Authorization": "Bearer internal-service-token"},
            json={"page_url": "https://provider.example.test/programme"},
        )

    assert response.status_code == 403
    assert "not approved" in response.json()["detail"]
    assert service.calls == [(str(PROVIDER_ID), "https://provider.example.test/programme")]


@pytest.mark.asyncio
async def test_inspection_returns_service_unavailable_when_allowlist_is_missing() -> None:
    app, _service = create_app()
    del app.state.official_opportunity_review_settings
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            headers={"Authorization": "Bearer internal-service-token"},
            json={"page_url": "https://provider.example.test/programme"},
        )

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_inspection_returns_service_unavailable_when_inspector_is_missing() -> None:
    app, _service = create_app()
    del app.state.akin_official_page_inspection_service
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            headers={"Authorization": "Bearer internal-service-token"},
            json={"page_url": "https://provider.example.test/programme"},
        )

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_inspection_normalizes_case_and_terminal_dot_for_exact_hostname_lookup() -> None:
    app, service = create_app()
    page_url = "https://PROVIDER.EXAMPLE.TEST./programme"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/official-pages/inspect-for-akin",
            headers={"Authorization": "Bearer internal-service-token"},
            json={"page_url": page_url},
        )

    assert response.status_code == 200
    assert service.calls == [(str(PROVIDER_ID), page_url)]
