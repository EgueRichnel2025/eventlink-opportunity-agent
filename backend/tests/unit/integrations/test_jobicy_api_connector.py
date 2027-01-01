"""Offline contract tests for the public Jobicy remote-jobs API adapter."""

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
from opportunity_agent.integrations.jobicy_api_connector import (
    JobicyApiConnector,
    JobicyListingStatus,
)

SOURCE_ID = new_entity_id()


def job(
    job_id: int,
    *,
    geo: str = "Worldwide",
    url: str | None = None,
    description: str = "<p>Do not retain this full HTML description.</p>",
) -> dict[str, object]:
    return {
        "id": job_id,
        "url": url or f"https://jobicy.com/jobs/{job_id}-software-engineer",
        "jobTitle": f"Software Engineer {job_id}",
        "companyName": "Example Remote Inc.",
        "jobType": ["Full-Time", "Contract"],
        "jobIndustry": ["Engineering", "Data Science"],
        "jobGeo": geo,
        "jobLevel": "Midweight",
        "jobExcerpt": "<p>Build <strong>reliable systems</strong> with Python &amp; SQL.</p>",
        "jobDescription": description,
        "pubDate": "2026-12-31T05:52:01+00:00",
        "expiryDate": "2027-01-30T23:59:59+00:00",
        "salaryMin": 50000,
        "salaryMax": 70000,
        "salaryCurrency": "USD",
        "salaryPeriod": "yearly",
    }


def payload(
    jobs: list[dict[str, object]],
    *,
    next_cursor: str | None = None,
    has_more: bool = False,
) -> dict[str, object]:
    return {
        "success": True,
        "statusCode": 200,
        "jobCount": len(jobs),
        "nextCursor": next_cursor,
        "hasMore": has_more,
        "friendlyNotice": "Please credit Jobicy and link to the source.",
        "jobs": jobs,
    }


def make_connector(handler, *, page_size: int = 10):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        trust_env=False,
    )
    connector = JobicyApiConnector(
        source_id=SOURCE_ID,
        max_results_per_discovery=page_size,
        http_client=client,
    )
    return connector, client


@pytest.mark.asyncio
async def test_discovery_maps_only_bounded_public_metadata_and_preserves_jobicy_attribution():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.method == "GET"
        assert request.url.host == "jobicy.com"
        assert request.url.path == "/api/jobs"
        assert request.headers["accept"] == "application/json"
        assert "authorization" not in request.headers
        assert request.url.params["count"] == "5"
        return httpx.Response(
            200,
            headers={"content-type": "application/json; charset=utf-8"},
            json=payload([job(173747, geo="USA")]),
        )

    connector, client = make_connector(handler, page_size=5)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=5)
        )
    finally:
        await client.aclose()

    assert len(requests) == 1
    assert result.source_id == SOURCE_ID
    assert result.content_type == "application/json"
    assert len(result.items) == 1
    item = result.items[0]
    assert item.identity.external_item_id == "173747"
    assert item.identity.canonical_url == "https://jobicy.com/jobs/173747-software-engineer"
    assert item.provenance.original_url == item.identity.canonical_url
    assert item.provenance.connector_id == "jobicy-public-jobs-api-v1"
    assert item.author_label == "Jobicy"
    assert item.published_at.isoformat() == "2026-12-31T05:52:01+00:00"
    metadata = json.loads(item.snippet or "{}")
    assert metadata["provider"] == "Jobicy"
    assert metadata["collection"] == "remote_jobs"
    assert metadata["employer"] == "Example Remote Inc."
    assert metadata["geographic_eligibility"] == "USA"
    assert metadata["employment_types"] == ["Full-Time", "Contract"]
    assert metadata["industry_categories"] == ["Engineering", "Data Science"]
    assert metadata["salary_min"] == 50000
    assert metadata["salary_max"] == 70000
    assert metadata["salary_currency"] == "USD"
    assert metadata["salary_period"] == "yearly"
    assert "required_attribution" in metadata
    assert "jobDescription" not in item.snippet
    assert "Do not retain this full HTML description" not in item.snippet
    assert item.normalized_text == "Build reliable systems with Python & SQL."
    assert "geographic_eligibility" not in item.completeness.missing_fields
    assert "éligibilité" in metadata["eligibility_notice"]


@pytest.mark.asyncio
async def test_opaque_cursor_is_sent_to_next_page_and_persisted_without_fake_offsets():
    cursor = "opaque-cursor-from-jobicy"
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url.params["count"] == "2"
        if len(requests) == 1:
            assert "cursor" not in request.url.params
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=payload([job(173747), job(173746)], next_cursor=cursor, has_more=True),
            )
        assert request.url.params["cursor"] == cursor
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=payload([job(173745)], has_more=False),
        )

    connector, client = make_connector(handler, page_size=2)
    try:
        first = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2)
        )
        assert first.pagination is not None
        second = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=None,
                limit=2,
                cursor_token=first.pagination.next_cursor_token,
                previous_page_fingerprint=first.pagination.page_fingerprint,
            )
        )
    finally:
        await client.aclose()

    assert [item.identity.external_item_id for item in first.items] == ["173747", "173746"]
    assert [item.identity.external_item_id for item in second.items] == ["173745"]
    assert first.pagination is not None
    assert first.pagination.uses_opaque_cursor is True
    assert first.pagination.expected_start_record_num == 0
    assert first.pagination.next_start_record_num == 0
    assert first.pagination.total_results == 0
    assert first.pagination.next_cursor_token == cursor
    assert second.pagination is not None
    assert second.pagination.next_cursor_token is None
    assert second.pagination.uses_opaque_cursor is True
    assert first.pagination.query_fingerprint == second.pagination.query_fingerprint


@pytest.mark.asyncio
async def test_cursor_scope_is_stable_and_changes_for_another_query_scope():
    connector, client = make_connector(lambda _request: httpx.Response(500))
    first_scope = new_entity_id()
    second_scope = new_entity_id()
    try:
        first = connector.discovery_cursor_key(
            ConnectorDiscoveryRequest(
                query_id=None, job_id=new_entity_id(), keyword="python", cursor_scope_id=first_scope
            )
        )
        repeat = connector.discovery_cursor_key(
            ConnectorDiscoveryRequest(
                query_id=None, job_id=new_entity_id(), keyword="python", cursor_scope_id=first_scope
            )
        )
        second = connector.discovery_cursor_key(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=new_entity_id(),
                keyword="python",
                cursor_scope_id=second_scope,
            )
        )
    finally:
        await client.aclose()
    assert first == repeat
    assert first != second


@pytest.mark.asyncio
async def test_expired_opaque_cursor_restarts_once_without_using_the_stale_token():
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.params.get("cursor") == "expired":
            return httpx.Response(
                400, headers={"content-type": "application/json"}, json={"error": "Expired cursor"}
            )
        assert "cursor" not in request.url.params
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=payload([job(173747)], next_cursor="replacement", has_more=True),
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10, cursor_token="expired")
        )
    finally:
        await client.aclose()

    assert len(requests) == 2
    assert requests[0].url.params["cursor"] == "expired"
    assert "cursor" not in requests[1].url.params
    assert result.pagination is not None
    assert result.pagination.expected_cursor_token == "expired"
    assert result.pagination.next_cursor_token == "replacement"


@pytest.mark.asyncio
async def test_provider_job_url_must_be_a_first_party_jobicy_listing():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=payload([job(1, url="https://attacker.example/apply")]),
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10)
        )
    finally:
        await client.aclose()
    assert result.items == ()


@pytest.mark.asyncio
async def test_keyword_length_is_validated_before_network_io():
    requests = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(500)

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as error:
            await connector.discover(
                ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10, keyword="x")
            )
    finally:
        await client.aclose()
    assert error.value.operational_status is OperationalStatus.DEGRADED
    assert requests == 0


@pytest.mark.asyncio
async def test_rate_limit_is_reported_as_rate_limited():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"retry-after": "2"})

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as error:
            await connector.discover(
                ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10)
            )
    finally:
        await client.aclose()
    assert error.value.operational_status is OperationalStatus.RATE_LIMITED


@pytest.mark.asyncio
async def test_health_check_is_a_small_read_only_public_api_probe():
    def handler(request: httpx.Request) -> httpx.Response:
        assert dict(request.url.params) == {"count": "1"}
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=payload([job(1)]),
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.check_health()
    finally:
        await client.aclose()
    assert result.content_type == "application/json"
    assert result.bytes_received > 0


@pytest.mark.asyncio
async def test_batch_status_distinguishes_active_closed_and_unknown():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/jobs/status"
        assert dict(request.url.params) == {"ids": "11,12,13"}
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={
                "success": True,
                "count": 3,
                "jobs": [
                    {"id": 11, "status": "active"},
                    {"id": 12, "status": "closed"},
                    {"id": 13, "status": "unknown"},
                ],
            },
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.check_listing_status([11, 12, 13])
    finally:
        await client.aclose()
    assert result == {
        11: JobicyListingStatus.ACTIVE,
        12: JobicyListingStatus.CLOSED,
        13: JobicyListingStatus.UNKNOWN,
    }


@pytest.mark.asyncio
async def test_batch_status_rejects_incomplete_or_malformed_results():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={
                "success": True,
                "count": 1,
                "jobs": [{"id": 11, "status": "closed"}],
            },
        )

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure):
            await connector.check_listing_status([11, 12])
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_batch_status_rejects_duplicate_or_invalid_input_before_network_io():
    requests = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal requests
        requests += 1
        return httpx.Response(500)

    connector, client = make_connector(handler)
    try:
        with pytest.raises(ValueError):
            await connector.check_listing_status([11, 11])
        with pytest.raises(ValueError):
            await connector.check_listing_status([0])
        with pytest.raises(ValueError):
            await connector.check_listing_status([])
    finally:
        await client.aclose()
    assert requests == 0
