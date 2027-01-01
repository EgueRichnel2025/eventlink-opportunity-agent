"""Offline tests for TED's anonymous Search API v3 connector."""

import json

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.ted_notices_api_connector import TedNoticesApiConnector
from opportunity_agent.integrations.ted_notices_metadata_extractor import (
    TedNoticesMetadataExtractor,
)


def _notice() -> dict[str, object]:
    return {
        "publication-number": "831830-2026",
        "notice-type": "cn-standard",
        "notice-title": {"fra": "Travaux de rénovation", "eng": "Renovation works"},
        "buyer-name": {"fra": ["IDELUX Environnement"]},
        "buyer-country": ["BEL"],
        "publication-date": "2026-12-01+01:00",
        "deadline-receipt-tender-date-lot": ["2027-02-01+01:00"],
        "classification-cpv": ["42670000", "42670000"],
    }


def _connector(handler):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=False, trust_env=False
    )
    return TedNoticesApiConnector(source_id=new_entity_id(), http_client=client), client


@pytest.mark.asyncio
async def test_discovery_uses_anonymous_iteration_and_preserves_notice_metadata() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={
                "notices": [_notice()],
                "totalNoticeCount": 1,
                "iterationNextToken": "next-1",
                "timedOut": False,
            },
        )

    connector, client = _connector(handler)
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=10))
    finally:
        await client.aclose()
    assert len(requests) == 1
    body = json.loads(requests[0].content)
    assert body["paginationMode"] == "ITERATION"
    assert body["scope"] == "ACTIVE"
    assert "notice-title" in body["fields"]
    assert "notice-type IN (cn-standard" in body["query"]
    assert len(result.items) == 1
    item = result.items[0]
    assert item.title == "Travaux de rénovation"
    assert item.identity.external_item_id == "831830-2026"
    assert item.identity.canonical_url == "https://ted.europa.eu/en/notice/-/detail/831830-2026"
    metadata = json.loads(item.snippet or "{}")
    assert metadata["buyer"] == "IDELUX Environnement"
    assert metadata["deadline"] == "2027-02-01"
    assert metadata["required_attribution"].startswith("Source : TED")
    assert item.normalized_text is None
    assert result.pagination is not None
    assert result.pagination.next_cursor_token == "next-1"
    assertions = TedNoticesMetadataExtractor().extract(item)
    category = next(row for row in assertions if row.field_path == "opportunity.category")
    assert category.status is AssertionStatus.INFERRED
    assert category.assertions[0].value == "TENDER"


@pytest.mark.asyncio
async def test_timed_out_search_is_not_treated_as_complete() -> None:
    connector, client = _connector(
        lambda request: httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={"notices": [], "totalNoticeCount": 0, "timedOut": True},
        )
    )
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
        assert captured.value.code == "TED_QUERY_TIMED_OUT"
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_rejects_malformed_publication_number() -> None:
    notice = _notice()
    notice["publication-number"] = "https://evil.example/notice"
    connector, client = _connector(
        lambda request: httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={"notices": [notice], "totalNoticeCount": 1, "timedOut": False},
        )
    )
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=10))
    finally:
        await client.aclose()
    assert result.items == ()
