"""Offline tests for the metadata-only Grants.watch API connector."""

import json
from datetime import UTC, datetime

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.grants_watch_api_connector import GrantsWatchApiConnector
from opportunity_agent.integrations.grants_watch_metadata_extractor import (
    GrantsWatchMetadataExtractor,
)


def _row() -> dict[str, object]:
    return {
        "id": "round-123",
        "program": "science-grant",
        "program_name": "Science Grant",
        "org_name": "Research Foundation",
        "round_name": "2027 round",
        "size": "Up to $10,000",
        "opens": "2027-01-01",
        "closes": "2027-03-31",
        "basis": "published_deadline",
        "wires": ["science", "research"],
        "eligibility": ["Individuals worldwide may apply."],
        "geography": ["Worldwide"],
        "eligibility_is_personalized": False,
        "apply_url": "https://apply.example/form",
        "source": "https://funder.example/call",
        "href": "/programs/science-grant",
    }


def _response(cursor: str | None = None) -> dict[str, object]:
    return {"data": [_row()], "meta": {"snapshot": "snapshot-1", "total": 1, "next_cursor": cursor}}


def _connector(handler):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=False, trust_env=False
    )
    return GrantsWatchApiConnector(source_id=new_entity_id(), http_client=client), client


@pytest.mark.asyncio
async def test_discovery_stores_only_registry_metadata_and_preserves_attribution_and_links() -> (
    None
):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200, headers={"content-type": "application/json"}, json=_response("next-token")
        )

    connector, client = _connector(handler)
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=10))
    finally:
        await client.aclose()
    assert len(seen) == 1 and seen[0].url.host == "grants.watch"
    assert seen[0].url.params["limit"] == "10"
    assert len(result.items) == 1
    item = result.items[0]
    assert item.identity.external_item_id == "round-123"
    assert item.identity.canonical_url == "https://grants.watch/programs/science-grant"
    assert item.normalized_text is None
    metadata = json.loads(item.snippet or "{}")
    assert metadata["registry_license"] == "CC BY 4.0"
    assert metadata["required_attribution"].startswith("Funding registry data")
    assert metadata["original_source_url"] == "https://funder.example/call"
    assert metadata["application_url"] == "https://apply.example/form"
    assert result.pagination is not None and result.pagination.next_cursor_token == "next-token"
    assertions = GrantsWatchMetadataExtractor().extract(item, extracted_at=datetime.now(UTC))
    explicit = {assessment.field_path for assessment in assertions if assessment.assertions}
    assert {
        "opportunity.title",
        "opportunity.organizer",
        "application.deadline",
        "application.url",
        "eligibility.description",
    } <= explicit


@pytest.mark.asyncio
async def test_health_probe_validates_api_envelope() -> None:
    connector, client = _connector(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json"}, json=_response()
        )
    )
    try:
        result = await connector.check_health()
    finally:
        await client.aclose()
    assert result.content_type == "application/json"
    assert result.bytes_received > 0


@pytest.mark.asyncio
async def test_rejects_non_registry_listing_hosts() -> None:
    row = _row()
    row["href"] = "https://evil.example/programs/clone"
    connector, client = _connector(
        lambda request: httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={"data": [row], "meta": {"snapshot": "x", "total": 1}},
        )
    )
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=10))
    finally:
        await client.aclose()
    assert result.items == ()
