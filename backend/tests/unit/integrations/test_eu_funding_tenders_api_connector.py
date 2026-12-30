"""Offline HTTP-contract tests for the European Commission Search API adapter."""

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
from opportunity_agent.integrations.eu_funding_tenders_api_connector import (
    EUFundingTendersApiConnector,
)

SOURCE_ID = new_entity_id()


def topic(
    identifier: str, *, status: str = "31094501", url: str | None = None
) -> dict[str, object]:
    return {
        "reference": f"{identifier}-reference",
        "url": url
        or "https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/"
        f"opportunities/topic-details/{identifier}",
        "content": f"Research and innovation call {identifier}",
        "metadata": {
            "identifier": [identifier],
            "reference": [f"{identifier}-reference"],
            "type": ["1"],
            "status": [status],
            "title": [f"Research and innovation call {identifier}"],
            "caName": ["European Commission"],
            "startDate": ["2027-02-15T00:00:00.000+0000"],
            "deadlineDate": ["2027-06-30T17:00:00.000+0000"],
            "deadlineModel": ["single-stage"],
            "callIdentifier": ["HORIZON-CL4-2027-01"],
            "callTitle": ["DIGITAL"],
            "frameworkProgramme": ["43108390"],
            "typesOfAction": ["HORIZON Research and Innovation Actions"],
            "keywords": [identifier, "HORIZON-CL4-2027-01"],
            "language": ["en"],
        },
    }


def response(
    *, page: int = 1, total: int = 1, results: list[dict[str, object]]
) -> dict[str, object]:
    return {
        "apiVersion": "2026.1",
        "totalResults": total,
        "pageNumber": page,
        "pageSize": len(results),
        "results": results,
    }


def make_connector(handler, *, max_results: int = 2):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        trust_env=False,
    )
    return EUFundingTendersApiConnector(
        source_id=SOURCE_ID,
        max_results_per_discovery=max_results,
        http_client=client,
    ), client


@pytest.mark.asyncio
async def test_discovery_sends_official_multipart_search_and_maps_whitelisted_metadata() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.method == "POST"
        assert request.url.host == "api.tech.ec.europa.eu"
        assert request.url.path.endswith("/search")
        assert request.url.params["apiKey"] == "SEDIA"
        assert request.url.params["text"] == "artificial intelligence"
        assert request.url.params["pageSize"] == "2"
        assert request.url.params["pageNumber"] == "1"
        assert request.headers["content-type"].startswith("multipart/form-data;")
        assert b'name="languages"' in request.content
        assert b'["en"]' in request.content
        assert request.headers["accept"] == "application/json"
        assert b'"type":["1","8"]' in request.content
        assert b'"status":["31094501","31094502"]' in request.content
        assert b'"DATASOURCE":"SEDIA"' in request.content
        assert b'"destinationDetails"' not in request.content
        assert b'"displayFields"' in request.content
        return httpx.Response(
            200,
            headers={"content-type": "application/json; charset=utf-8"},
            json=response(results=[topic("HORIZON-CL4-2027-01-01")]),
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=None,
                limit=2,
                keyword=" artificial intelligence ",
            )
        )
    finally:
        await client.aclose()

    assert len(requests) == 1
    assert result.source_id == SOURCE_ID
    assert result.content_type == "application/json"
    assert len(result.items) == 1
    item = result.items[0]
    assert item.identity.external_item_id == "HORIZON-CL4-2027-01-01"
    assert item.title == "Research and innovation call HORIZON-CL4-2027-01-01"
    assert item.author_label == "European Commission Funding & Tenders Portal"
    assert item.language is not None and str(item.language) == "en"
    assert item.provenance.connector_id == "eu-funding-tenders-api-v1"
    assert item.published_at is None
    assert item.source_updated_at is None
    assert item.normalized_text is None
    assert "eligibility or applicant data inferred" in item.completeness.limitations[0]
    metadata = json.loads(item.snippet or "{}")
    assert metadata["topic_identifier"] == "HORIZON-CL4-2027-01-01"
    assert metadata["organizer"] == "European Commission"
    assert metadata["deadline_date"] == "2027-06-30T17:00:00.000+0000"
    assert metadata["types_of_action"] == ["HORIZON Research and Innovation Actions"]
    assert "required_attribution" in metadata
    assert result.pagination is not None
    assert result.pagination.total_results == 1
    assert result.pagination.next_start_record_num == 0


@pytest.mark.asyncio
async def test_french_query_uses_only_the_french_index_to_avoid_translation_duplicates() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["text"] == "opportunités pour étudiants en IA"
        assert b'name="languages"' in request.content
        assert b'["fr"]' in request.content
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response(
                results=[
                    {
                        **topic("HORIZON-CL4-2027-01-01"),
                        "content": "Appel de recherche en intelligence artificielle",
                        "metadata": {
                            **topic("HORIZON-CL4-2027-01-01")["metadata"],
                            "language": ["fr"],
                            "title": ["Appel de recherche en intelligence artificielle"],
                        },
                    }
                ]
            ),
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=None,
                limit=2,
                keyword="opportunités pour étudiants en IA",
            )
        )
    finally:
        await client.aclose()
    assert len(result.items) == 1
    assert result.items[0].language is not None
    assert str(result.items[0].language) == "fr"


@pytest.mark.asyncio
async def test_pagination_advances_page_number_and_keeps_stable_query_fingerprint() -> None:
    seen: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.params["pageNumber"], request.url.params["pageSize"]))
        page = int(request.url.params["pageNumber"])
        rows = (
            [topic("HORIZON-CL4-2027-01-01"), topic("HORIZON-CL4-2027-01-02")]
            if page == 1
            else [topic("HORIZON-CL4-2027-01-03")]
        )
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response(page=page, total=3, results=rows),
        )

    connector, client = make_connector(handler)
    try:
        first = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2)
        )
        second = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=None,
                limit=2,
                start_record_num=2,
                previous_page_fingerprint=first.pagination.page_fingerprint,
            )
        )
    finally:
        await client.aclose()

    assert seen == [("1", "2"), ("2", "2")]
    assert first.pagination is not None and first.pagination.next_start_record_num == 2
    assert second.pagination is not None and second.pagination.next_start_record_num == 0
    assert first.pagination.query_fingerprint == second.pagination.query_fingerprint
    assert [item.identity.external_item_id for item in second.items] == ["HORIZON-CL4-2027-01-03"]


@pytest.mark.asyncio
async def test_health_check_is_a_bounded_single_result_search() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["pageSize"] == "1"
        assert request.url.params["pageNumber"] == "1"
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response(results=[]),
        )

    connector, client = make_connector(handler)
    assert connector.health_operation.value == "DISCOVER"
    assert connector.health_purpose == "opportunity_discovery"
    try:
        result = await connector.check_health()
    finally:
        await client.aclose()
    assert result.content_type == "application/json"
    assert result.bytes_received > 0


@pytest.mark.asyncio
async def test_empty_page_before_reported_total_is_not_treated_as_no_results() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response(total=10, results=[]),
        )

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.discover(ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2))
    finally:
        await client.aclose()
    assert captured.value.code == "EU_FT_EMPTY_PAGE_BEFORE_TOTAL"


@pytest.mark.asyncio
async def test_non_portal_urls_and_unapproved_record_types_are_ignored() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        invalid_url = topic(
            "HORIZON-CL4-2027-01-01",
            url="https://attacker.example/topic/HORIZON-CL4-2027-01-01",
        )
        tender = topic("HORIZON-CL4-2027-01-02")
        cast_metadata = tender["metadata"]
        assert isinstance(cast_metadata, dict)
        cast_metadata["type"] = ["0"]
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response(total=2, results=[invalid_url, tender]),
        )

    connector, client = make_connector(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2)
        )
    finally:
        await client.aclose()
    assert result.items == ()


@pytest.mark.asyncio
async def test_http_redirects_are_rejected_without_following_them() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            302,
            headers={"location": "https://attacker.example/redirect"},
            json=response(results=[]),
        )

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
    finally:
        await client.aclose()
    assert captured.value.code == "EU_FT_REDIRECT_REJECTED"


@pytest.mark.asyncio
async def test_rate_limiting_is_exposed_as_a_source_operational_state() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={})

    connector, client = make_connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
    finally:
        await client.aclose()
    assert captured.value.code == "EU_FT_RATE_LIMITED"
    assert captured.value.operational_status is OperationalStatus.RATE_LIMITED


@pytest.mark.asyncio
async def test_cursor_key_changes_when_keyword_or_scope_changes() -> None:
    connector, client = make_connector(lambda _request: httpx.Response(500))
    try:
        base = ConnectorDiscoveryRequest(
            query_id=None,
            job_id=None,
            keyword="AI",
            cursor_scope_id=new_entity_id(),
        )
        same_scope = ConnectorDiscoveryRequest(
            query_id=None,
            job_id=new_entity_id(),
            keyword="AI",
            cursor_scope_id=base.cursor_scope_id,
        )
        other_scope = ConnectorDiscoveryRequest(
            query_id=None,
            job_id=None,
            keyword="AI",
            cursor_scope_id=new_entity_id(),
        )
        other_keyword = ConnectorDiscoveryRequest(
            query_id=None,
            job_id=None,
            keyword="climate",
            cursor_scope_id=base.cursor_scope_id,
        )
        assert connector.discovery_cursor_key(base) == connector.discovery_cursor_key(same_scope)
        assert connector.discovery_cursor_key(base) != connector.discovery_cursor_key(other_scope)
        assert connector.discovery_cursor_key(base) != connector.discovery_cursor_key(other_keyword)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_repeated_page_fingerprint_is_rejected() -> None:
    rows = [topic("HORIZON-CL4-2027-01-01")]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response(page=int(request.url.params["pageNumber"]), total=3, results=rows),
        )

    connector, client = make_connector(handler)
    try:
        first = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2)
        )
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.discover(
                ConnectorDiscoveryRequest(
                    query_id=None,
                    job_id=None,
                    limit=2,
                    start_record_num=2,
                    previous_page_fingerprint=first.pagination.page_fingerprint,
                )
            )
        assert captured.value.code == "EU_FT_PAGINATION_STALLED"
    finally:
        await client.aclose()
