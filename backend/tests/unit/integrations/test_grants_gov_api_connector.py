"""Offline contract tests for the public Grants.gov REST API adapter."""

import hashlib
import json
from datetime import date

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceOperation,
)
from opportunity_agent.integrations.grants_gov_api_connector import GrantsGovApiConnector

SOURCE_ID = new_entity_id()


def response_payload(data: dict[str, object]) -> dict[str, object]:
    return {"errorcode": 0, "msg": "Webservice Succeeds", "data": data}


def connector_for(handler) -> tuple[GrantsGovApiConnector, httpx.AsyncClient]:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        trust_env=False,
    )
    connector = GrantsGovApiConnector(
        source_id=SOURCE_ID,
        max_results_per_discovery=5,
        http_client=client,
    )
    return connector, client


@pytest.mark.asyncio
async def test_discovery_cursor_key_is_scoped_by_durable_query_id() -> None:
    connector, client = connector_for(lambda _request: httpx.Response(500))
    first_query_id = new_entity_id()
    second_query_id = new_entity_id()
    try:
        first = connector.discovery_cursor_key(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=new_entity_id(),
                keyword="same title",
                cursor_scope_id=first_query_id,
            )
        )
        first_repeat = connector.discovery_cursor_key(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=new_entity_id(),
                keyword="same title",
                cursor_scope_id=first_query_id,
            )
        )
        second = connector.discovery_cursor_key(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=new_entity_id(),
                keyword="same title",
                cursor_scope_id=second_query_id,
            )
        )
        unscoped = connector.discovery_cursor_key(
            ConnectorDiscoveryRequest(query_id=None, job_id=new_entity_id(), keyword="same title")
        )
    finally:
        await client.aclose()

    assert first == first_repeat
    assert first != second
    assert first != unscoped


@pytest.mark.asyncio
async def test_discovery_searches_then_fetches_details_and_preserves_source_metadata() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.method == "POST"
        assert request.headers["accept"] == "application/json"
        assert request.headers["user-agent"].startswith("EventLinkOpportunityAgent/")
        assert "authorization" not in request.headers
        if request.url.path.endswith("/search2"):
            body = json.loads(request.content)
            assert body == {
                "rows": 2,
                "oppStatuses": "posted",
                "startRecordNum": 0,
                "keyword": "artificial intelligence",
            }
            return httpx.Response(
                200,
                headers={"content-type": "application/json; charset=utf-8"},
                json=response_payload(
                    {
                        "hitCount": 1,
                        "startRecord": 0,
                        "oppHits": [
                            {
                                "id": "365001",
                                "number": "NSF-27-001",
                                "title": "AI research opportunity",
                                "agencyCode": "NSF",
                                "agencyName": "National Science Foundation",
                                "openDate": "12/01/2026",
                                "closeDate": "02/15/2027",
                                "oppStatus": "posted",
                                "docType": "synopsis",
                            }
                        ],
                    }
                ),
            )
        assert request.url.path.endswith("/fetchOpportunity")
        assert json.loads(request.content) == {"opportunityId": 365001}
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response_payload(
                {
                    "id": 365001,
                    "opportunityNumber": "NSF-27-001",
                    "opportunityTitle": "AI research opportunity",
                    "owningAgencyCode": "NSF",
                    "synopsis": {
                        "agencyCode": "NSF",
                        "agencyName": "National Science Foundation",
                        "applicantTypes": [{"id": "21", "description": "Individuals"}],
                        "additionalInformationOnEligibility": "Foreign applicants may apply.",
                        "fundingInstruments": [{"description": "Grant"}],
                        "fundingActivityCategories": [{"description": "Science and Technology"}],
                        "awardFloorFormatted": "$10,000",
                        "awardCeilingFormatted": "$100,000",
                        "costSharing": False,
                        "synopsisDesc": "<p>Research support for AI.</p>",
                        "postingDateStr": "2026-12-01-00-00-00",
                        "lastUpdatedDateStr": "2026-12-03-00-00-00",
                    },
                }
            ),
        )

    connector, client = connector_for(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=None,
                limit=2,
                keyword=" artificial intelligence ",
                cursor_scope_id=new_entity_id(),
            )
        )
    finally:
        await client.aclose()

    assert len(requests) == 2
    assert result.source_id == SOURCE_ID
    assert result.content_type == "application/json"
    assert len(result.items) == 1
    item = result.items[0]
    assert item.identity.external_item_id == "365001"
    assert item.identity.canonical_url == ("https://www.grants.gov/search-results-detail/365001")
    assert item.title == "AI research opportunity"
    assert item.author_label == "National Science Foundation"
    assert item.content_type == "application/json"
    assert item.language is not None and str(item.language) == "en"
    assert item.published_at == date(2026, 12, 1)
    assert item.source_updated_at == date(2026, 12, 3)
    assert item.normalized_text is None
    assert "full_synopsis_not_persisted_metadata_only" in item.completeness.limitations
    assert item.snippet is not None
    metadata = json.loads(item.snippet)
    assert metadata["applicant_types"] == ["Individuals"]
    assert metadata["eligibility_text"] == "Foreign applicants may apply."
    assert metadata["close_date"] == "02/15/2027"
    assert metadata["award_ceiling"] == "$100,000"
    assert metadata["required_attribution"] == (
        "This product uses the Grants.gov API but is not endorsed or certified by "
        "the U.S. Department of Health and Human Services."
    )
    assert item.provenance.connector_id == "grants-gov-api-v1"
    assert item.provenance.query_id is None


@pytest.mark.asyncio
async def test_health_check_uses_a_minimal_search_request() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url.path.endswith("/search2")
        assert json.loads(request.content) == {
            "rows": 1,
            "oppStatuses": "posted",
            "startRecordNum": 0,
        }
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response_payload({"oppHits": []}),
        )

    connector, client = connector_for(handler)
    try:
        result = await connector.check_health()
    finally:
        await client.aclose()

    assert len(requests) == 1
    assert result.content_type == "application/json"
    assert result.bytes_received > 0


@pytest.mark.asyncio
async def test_rate_limit_is_reported_as_operational_rate_limited() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"content-type": "application/json"}, json={})

    connector, client = connector_for(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
    finally:
        await client.aclose()

    assert captured.value.code == "GRANTS_GOV_RATE_LIMITED"
    assert captured.value.operational_status is OperationalStatus.RATE_LIMITED


@pytest.mark.asyncio
async def test_api_error_payload_is_rejected_without_returning_untrusted_content() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={"errorcode": 9, "msg": "test failure", "data": {}},
        )

    connector, client = connector_for(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
    finally:
        await client.aclose()

    assert captured.value.code == "GRANTS_GOV_API_REPORTED_ERROR"
    assert captured.value.operational_status is OperationalStatus.DEGRADED


def test_connector_declares_detail_fetch_as_a_separate_governed_operation() -> None:
    connector, client = connector_for(
        lambda request: httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response_payload({"oppHits": []}),
        )
    )
    assert connector.access_method.value == "OFFICIAL_API"
    assert connector.health_operation is SourceOperation.DISCOVER
    assert connector.discovery_required_operations == (SourceOperation.FETCH_DETAILS,)
    import asyncio

    asyncio.run(client.aclose())


@pytest.mark.asyncio
async def test_discovery_uses_persisted_offset_and_returns_next_page_cursor() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/search2"):
            body = json.loads(request.content)
            assert body["rows"] == 2
            assert body["startRecordNum"] == 3
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=response_payload(
                    {
                        "hitCount": 10,
                        "startRecord": 3,
                        "oppHits": [
                            {"id": "510001", "title": "First page-three item"},
                            {"id": "510002", "title": "Second page-three item"},
                        ],
                    }
                ),
            )
        opportunity_id = json.loads(request.content)["opportunityId"]
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response_payload(
                {
                    "id": opportunity_id,
                    "opportunityTitle": f"Opportunity {opportunity_id}",
                    "synopsis": {"agencyName": "Test Agency"},
                }
            ),
        )

    connector, client = connector_for(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=None,
                limit=2,
                start_record_num=3,
            )
        )
    finally:
        await client.aclose()

    assert len(requests) == 3
    page = result.pagination
    assert page is not None
    assert page.expected_start_record_num == 3
    assert page.page_start_record_num == 3
    assert page.next_start_record_num == 5
    assert page.total_results == 10
    assert page.page_size == 2
    assert page.query_fingerprint == connector.discovery_cursor_key(
        ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2, start_record_num=3)
    )
    assert page.page_fingerprint == hashlib.sha256(b"[510001,510002]").hexdigest()
    assert [item.identity.external_item_id for item in result.items] == ["510001", "510002"]


@pytest.mark.asyncio
async def test_discovery_wraps_cursor_after_last_page() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search2"):
            assert json.loads(request.content)["startRecordNum"] == 8
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=response_payload(
                    {
                        "hitCount": 10,
                        "startRecord": 8,
                        "oppHits": [{"id": "510009"}, {"id": "510010"}],
                    }
                ),
            )
        opportunity_id = json.loads(request.content)["opportunityId"]
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response_payload({"id": opportunity_id, "opportunityTitle": "Last page"}),
        )

    connector, client = connector_for(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=2, start_record_num=8)
        )
    finally:
        await client.aclose()

    assert result.pagination is not None
    assert result.pagination.next_start_record_num == 0
    assert result.pagination.page_size == 2


@pytest.mark.asyncio
async def test_discovery_restarts_at_zero_when_saved_offset_is_past_shrunk_result_set() -> None:
    search_offsets: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/search2"):
            offset = json.loads(request.content)["startRecordNum"]
            search_offsets.append(offset)
            if offset > 0:
                return httpx.Response(
                    200,
                    headers={"content-type": "application/json"},
                    json=response_payload({"hitCount": 2, "startRecord": offset, "oppHits": []}),
                )
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json=response_payload(
                    {"hitCount": 2, "startRecord": 0, "oppHits": [{"id": "510001"}]}
                ),
            )
        opportunity_id = json.loads(request.content)["opportunityId"]
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response_payload({"id": opportunity_id, "opportunityTitle": "Restarted page"}),
        )

    connector, client = connector_for(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=None,
                limit=1,
                start_record_num=50,
                previous_page_fingerprint=hashlib.sha256(b"[510001]").hexdigest(),
            )
        )
    finally:
        await client.aclose()

    assert search_offsets == [50, 0]
    assert result.pagination is not None
    assert result.pagination.expected_start_record_num == 50
    assert result.pagination.page_start_record_num == 0
    assert result.pagination.next_start_record_num == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("start_offset", "limit", "hit_count", "hit_ids", "expected_code"),
    [
        (0, 1, 3, [510001, 510002], "GRANTS_GOV_PAGE_SIZE_EXCEEDED"),
        (1, 1, 1, [510002], "GRANTS_GOV_PAGE_EXCEEDS_HIT_COUNT"),
    ],
)
async def test_discovery_rejects_rows_outside_the_declared_page_window(
    start_offset: int,
    limit: int,
    hit_count: int,
    hit_ids: list[int],
    expected_code: str,
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url.path.endswith("/search2")
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response_payload(
                {
                    "hitCount": hit_count,
                    "startRecord": start_offset,
                    "oppHits": [{"id": str(value)} for value in hit_ids],
                }
            ),
        )

    connector, client = connector_for(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.discover(
                ConnectorDiscoveryRequest(
                    query_id=None,
                    job_id=new_entity_id(),
                    limit=limit,
                    start_record_num=start_offset,
                )
            )
    finally:
        await client.aclose()

    assert captured.value.code == expected_code
    assert captured.value.operational_status is OperationalStatus.DEGRADED
    assert len(requests) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("initial_offset", "expected_offsets"),
    [(0, [0]), (50, [50, 0])],
)
async def test_discovery_retries_when_result_count_is_positive_but_page_is_empty(
    initial_offset: int, expected_offsets: list[int]
) -> None:
    search_offsets: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/search2")
        offset = json.loads(request.content)["startRecordNum"]
        search_offsets.append(offset)
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response_payload({"hitCount": 2, "startRecord": offset, "oppHits": []}),
        )

    connector, client = connector_for(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.discover(
                ConnectorDiscoveryRequest(
                    query_id=None,
                    job_id=new_entity_id(),
                    limit=1,
                    start_record_num=initial_offset,
                )
            )
    finally:
        await client.aclose()

    assert captured.value.code == "GRANTS_GOV_EMPTY_PAGE_WITH_RESULTS"
    assert captured.value.operational_status is OperationalStatus.UNAVAILABLE
    assert search_offsets == expected_offsets


@pytest.mark.asyncio
async def test_discovery_rejects_a_repeated_page_before_fetching_details() -> None:
    requests: list[httpx.Request] = []
    repeated_fingerprint = hashlib.sha256(b"[510001]").hexdigest()

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response_payload(
                {"hitCount": 10, "startRecord": 5, "oppHits": [{"id": "510001"}]}
            ),
        )

    connector, client = connector_for(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.discover(
                ConnectorDiscoveryRequest(
                    query_id=None,
                    job_id=None,
                    limit=1,
                    start_record_num=5,
                    previous_page_fingerprint=repeated_fingerprint,
                )
            )
    finally:
        await client.aclose()

    assert captured.value.code == "GRANTS_GOV_PAGINATION_STALLED"
    assert captured.value.operational_status is OperationalStatus.DEGRADED
    assert len(requests) == 1


def test_discovery_rejects_invalid_or_negative_pagination_state() -> None:
    with pytest.raises(ValueError):
        ConnectorDiscoveryRequest(query_id=None, job_id=None, start_record_num=-1)
    with pytest.raises(ValueError):
        ConnectorDiscoveryRequest(
            query_id=None, job_id=None, previous_page_fingerprint="not-a-digest"
        )


def test_grants_gov_connector_declares_keyword_search_support() -> None:
    assert GrantsGovApiConnector.supports_keyword_discovery is True


@pytest.mark.asyncio
async def test_discovery_keeps_next_page_cursor_when_all_raw_hits_are_unusable() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.url.path.endswith("/search2")
        assert json.loads(request.content)["startRecordNum"] == 0
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json=response_payload(
                {
                    "hitCount": 2,
                    "startRecord": 0,
                    "oppHits": [{"id": "not-a-valid-grants-gov-id"}],
                }
            ),
        )

    connector, client = connector_for(handler)
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(
                query_id=None,
                job_id=new_entity_id(),
                limit=1,
                keyword="climate innovation",
                cursor_scope_id=new_entity_id(),
            )
        )
    finally:
        await client.aclose()

    assert len(requests) == 1
    assert result.items == ()
    assert result.pagination is not None
    assert result.pagination.page_size == 1
    assert result.pagination.total_results == 2
    assert result.pagination.expected_start_record_num == 0
    assert result.pagination.page_start_record_num == 0
    assert result.pagination.next_start_record_num == 1
