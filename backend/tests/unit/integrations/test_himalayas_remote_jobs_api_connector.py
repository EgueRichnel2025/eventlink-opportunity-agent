"""Offline contract tests for Himalayas' public Remote Jobs API connector."""

from __future__ import annotations

import json

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)
from opportunity_agent.integrations.himalayas_remote_jobs_api_connector import (
    HimalayasRemoteJobsApiConnector,
)

SOURCE_ID = new_entity_id()


def job(
    slug: str = "regional-network-management-intern-francophone-africa",
    *,
    company_slug: str = "aflatoun-international",
    guid: str | None = None,
    application_link: str = "https://careers.example.test/apply?job=123&source=himalayas",
    expiry: str = "2027-01-30T23:59:59Z",
) -> dict[str, object]:
    return {
        "guid": guid or f"https://himalayas.app/companies/{company_slug}/jobs/{slug}",
        "title": "Regional Network Management Intern Francophone Africa",
        "companyName": "Aflatoun International",
        "companySlug": company_slug,
        "employmentType": "Intern",
        "seniority": "Entry-level",
        "locationRestrictions": ["Benin", "Côte d’Ivoire", "Senegal"],
        "timezoneRestrictions": ["UTC+0", "UTC+1", "UTC+2"],
        "categories": ["Education", "Operations"],
        "parentCategories": ["Nonprofit"],
        "minSalary": 800,
        "maxSalary": 1200,
        "currency": "USD",
        "salaryPeriod": "month",
        "pubDate": "2026-12-30T10:15:00Z",
        "expiryDate": expiry,
        "applicationLink": application_link,
        "description": "DO NOT RETAIN THE FULL JOB DESCRIPTION",
        "excerpt": "DO NOT RETAIN THE EXCERPT",
        "companyLogo": "https://cdn.example.test/logo.png",
    }


def make_connector(handler, *, page_size: int = 20):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        trust_env=False,
    )
    connector = HimalayasRemoteJobsApiConnector(
        source_id=SOURCE_ID,
        max_results_per_discovery=page_size,
        minimum_request_interval_seconds=0,
        http_client=client,
    )
    return connector, client


def search_payload(jobs: list[dict[str, object]], *, total: int = 2065):
    return {
        "comments": [],
        "updatedAt": "2026-12-31T00:00:00Z",
        "offset": 0,
        "limit": 20,
        "totalCount": total,
        "jobs": jobs,
    }


@pytest.mark.asyncio
async def test_discovery_uses_official_search_then_verifies_listing_and_keeps_metadata_only():
    requests: list[httpx.Request] = []
    record = job()

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.method == "GET"
        assert request.headers["accept"] == "application/json"
        assert "authorization" not in request.headers
        if request.url.path == "/jobs/api/search":
            assert request.url.host == "himalayas.app"
            assert dict(request.url.params) == {
                "country": "BJ",
                "sort": "recent",
                "page": "1",
            }
            return httpx.Response(
                200,
                headers={"content-type": "application/json; charset=utf-8"},
                json=search_payload([record]),
            )
        assert request.url.path == (
            "/jobs/api/companies/aflatoun-international/jobs/"
            "regional-network-management-intern-francophone-africa"
        )
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={"job": record},
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=20)
        )
    finally:
        await client.aclose()

    assert len(requests) == 2
    assert result.source_id == SOURCE_ID
    assert result.content_type == "application/json"
    assert len(result.items) == 1
    item = result.items[0]
    assert item.identity.external_item_id == (
        "aflatoun-international/regional-network-management-intern-francophone-africa"
    )
    assert item.identity.canonical_url == record["guid"]
    assert item.provenance.original_url == record["guid"]
    assert item.provenance.connector_id == "himalayas-remote-jobs-public-api-v1"
    assert item.author_label == "Himalayas"
    assert item.published_at.isoformat() == "2026-12-30T10:15:00+00:00"
    assert item.normalized_text is None
    metadata = json.loads(item.snippet or "{}")
    assert metadata["provider"] == "Himalayas"
    assert metadata["company_name"] == "Aflatoun International"
    assert metadata["employment_type"] == "Intern"
    assert metadata["seniority"] == "Entry-level"
    assert metadata["location_restrictions"] == ["Benin", "Côte d’Ivoire", "Senegal"]
    assert metadata["timezone_restrictions"] == ["UTC+0", "UTC+1", "UTC+2"]
    assert metadata["categories"] == ["Education", "Operations"]
    assert metadata["salary_min"] == 800
    assert metadata["salary_max"] == 1200
    assert metadata["salary_currency"] == "USD"
    assert metadata["salary_period"] == "month"
    assert metadata["application_link"] == record["applicationLink"]
    assert metadata["status_verified_open"] is True
    assert "required_attribution" in metadata
    assert "description" not in metadata
    assert "excerpt" not in metadata
    assert "companyLogo" not in metadata
    assert "DO NOT RETAIN" not in item.snippet
    assert "cdn.example.test" not in item.snippet
    assert "location_restrictions" not in item.completeness.missing_fields


@pytest.mark.asyncio
async def test_short_nonempty_page_continues_even_when_total_count_is_an_estimate():
    requests: list[httpx.Request] = []
    first_record = job()

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/jobs/api/search":
            page = request.url.params["page"]
            if page == "1":
                return httpx.Response(
                    200,
                    headers={"content-type": "application/json"},
                    json=search_payload([first_record], total=2065),
                )
            assert page == "2"
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=search_payload([], total=2065),
            )
        return httpx.Response(
            200, headers={"content-type": "application/json"}, json={"job": first_record}
        )

    connector, client = make_connector(handler)
    try:
        first = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=20)
        )
        second = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=None,
                limit=20,
                cursor_token=first.pagination.next_cursor_token if first.pagination else None,
                previous_page_fingerprint=first.pagination.page_fingerprint
                if first.pagination
                else None,
            )
        )
    finally:
        await client.aclose()

    assert first.pagination is not None
    assert first.pagination.uses_opaque_cursor is True
    assert first.pagination.next_cursor_token == "page:2"
    assert first.pagination.total_results == 0
    assert second.pagination is not None
    assert second.pagination.next_cursor_token is None
    assert second.items == ()
    assert [
        request.url.params.get("page")
        for request in requests
        if request.url.path.endswith("/search")
    ] == ["1", "2"]


@pytest.mark.asyncio
async def test_closed_or_missing_listing_is_not_persisted():
    record = job()
    detail_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal detail_calls
        if request.url.path == "/jobs/api/search":
            return httpx.Response(
                200, headers={"content-type": "application/json"}, json=search_payload([record])
            )
        detail_calls += 1
        return httpx.Response(
            410, headers={"content-type": "application/json"}, json={"expired": True}
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=20)
        )
    finally:
        await client.aclose()
    assert detail_calls == 1
    assert result.items == ()


@pytest.mark.asyncio
async def test_malicious_listing_url_is_rejected_without_following_it():
    record = job(guid="https://attacker.example/companies/evil/jobs/fake")
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url.path == "/jobs/api/search"
        return httpx.Response(
            200, headers={"content-type": "application/json"}, json=search_payload([record])
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=20)
        )
    finally:
        await client.aclose()
    assert len(requests) == 1
    assert result.items == ()


@pytest.mark.asyncio
async def test_expired_records_are_skipped_before_individual_status_request():
    record = job(expiry="2026-12-01T00:00:00Z")
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200, headers={"content-type": "application/json"}, json=search_payload([record])
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=20)
        )
    finally:
        await client.aclose()
    assert len(requests) == 1
    assert result.items == ()


@pytest.mark.asyncio
async def test_keyword_filter_is_sent_as_q_and_invalid_short_keywords_are_rejected():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/jobs/api/search":
            assert request.url.params["q"] == "data science"
            return httpx.Response(
                200, headers={"content-type": "application/json"}, json=search_payload([])
            )
        raise AssertionError("No detail request expected for an empty search page")

    connector, client = make_connector(handler)
    try:
        await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=20, keyword="data science")
        )
        with pytest.raises(SourceConnectorFailure) as error:
            await connector.discover(
                ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=20, keyword="x")
            )
    finally:
        await client.aclose()
    assert error.value.operational_status is OperationalStatus.DEGRADED
    assert len(requests) == 1


@pytest.mark.asyncio
async def test_health_check_is_read_only_and_does_not_call_individual_listing_endpoint():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/jobs/api/search"
        assert dict(request.url.params) == {"country": "BJ", "sort": "recent", "page": "1"}
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=search_payload([job()]),
        )

    connector, client = make_connector(handler)
    try:
        health = await connector.check_health()
    finally:
        await client.aclose()
    assert health.content_type == "application/json"
    assert health.bytes_received > 0


@pytest.mark.asyncio
async def test_rate_limiting_is_reported_without_retrying_or_following_redirects():
    requests = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(429, headers={"retry-after": "10"})

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as error:
            await connector.discover(
                ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=20)
            )
    finally:
        await client.aclose()
    assert requests == 1
    assert error.value.operational_status is OperationalStatus.RATE_LIMITED


@pytest.mark.asyncio
async def test_listing_status_verification_returns_active_and_closed_states():
    active = job(slug="open-role")
    expired = job(slug="past-role", expiry="2026-12-01T00:00:00Z")
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/jobs/api/companies/aflatoun-international/jobs/open-role":
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json={"job": active},
            )
        if request.url.path == "/jobs/api/companies/aflatoun-international/jobs/past-role":
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json={"job": expired},
            )
        return httpx.Response(410, headers={"content-type": "application/json"})

    connector, client = make_connector(handler)
    try:
        statuses = await connector.check_listing_status(
            [
                "aflatoun-international/open-role",
                "aflatoun-international/past-role",
                "aflatoun-international/closed-role",
            ]
        )
    finally:
        await client.aclose()

    assert statuses == {
        "aflatoun-international/open-role": "active",
        "aflatoun-international/past-role": "closed",
        "aflatoun-international/closed-role": "closed",
    }
    assert len(calls) == 3


@pytest.mark.asyncio
async def test_listing_status_rejects_invalid_ids_before_network_io():
    requests = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(500)

    connector, client = make_connector(handler)
    try:
        with pytest.raises(ValueError, match="invalid slugs"):
            await connector.check_listing_status(["https://attacker.example/job"])
    finally:
        await client.aclose()
    assert requests == 0


@pytest.mark.asyncio
async def test_partial_page_cursor_revisits_page_without_skipping_remaining_records():
    first_record = job(slug="first-role")
    second_record = job(slug="second-role")
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/jobs/api/search":
            assert request.url.params["page"] == "1"
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=search_payload([first_record, second_record]),
            )
        if request.url.path.endswith("/first-role"):
            return httpx.Response(
                200, headers={"content-type": "application/json"}, json={"job": first_record}
            )
        if request.url.path.endswith("/second-role"):
            return httpx.Response(
                200, headers={"content-type": "application/json"}, json={"job": second_record}
            )
        raise AssertionError("Unexpected provider endpoint")

    connector, client = make_connector(handler)
    try:
        first = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=1)
        )
        second = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=None,
                limit=1,
                cursor_token=first.pagination.next_cursor_token if first.pagination else None,
                previous_page_fingerprint=(
                    first.pagination.page_fingerprint if first.pagination else None
                ),
            )
        )
    finally:
        await client.aclose()

    assert [item.identity.external_item_id for item in first.items] == [
        "aflatoun-international/first-role"
    ]
    assert first.pagination is not None
    assert first.pagination.next_cursor_token == "page:1:offset:1"
    assert [item.identity.external_item_id for item in second.items] == [
        "aflatoun-international/second-role"
    ]
    assert second.pagination is not None
    assert second.pagination.next_cursor_token == "page:2"
    assert len([request for request in requests if request.url.path == "/jobs/api/search"]) == 2
