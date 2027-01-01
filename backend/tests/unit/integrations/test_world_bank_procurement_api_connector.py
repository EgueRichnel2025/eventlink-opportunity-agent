"""Offline tests for the World Bank procurement metadata connector."""

import json

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.world_bank_procurement_api_connector import (
    WorldBankProcurementApiConnector,
)
from opportunity_agent.integrations.world_bank_procurement_metadata_extractor import (
    WorldBankProcurementMetadataExtractor,
)


def _row() -> dict[str, object]:
    return {
        "id": 1001,
        "bid_description": "Supply of laboratory equipment",
        "project_name": "Agricultural Development Project",
        "country_code": "BJ",
        "country_name": "Benin",
        "deadline_date": "31-Mar-2027",
        "notice_type": "Invitation for Bids",
        "procurement_category": "Goods",
        "procurement_method": "International Competitive Bidding",
        "project_id": "P123456",
        "publication_date": "01-Jan-2027",
        "region": "Africa",
        "sector": "Agriculture;Health",
        "url": "https://projects.worldbank.org/en/projects-operations/procurement-detail/OP00001001",
    }


def _connector(handler):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=False, trust_env=False
    )
    return WorldBankProcurementApiConnector(source_id=new_entity_id(), http_client=client), client


@pytest.mark.asyncio
async def test_discovery_preserves_world_bank_metadata_and_notice_link() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            json={"count": 101, "data": [_row()]},
        )

    connector, client = _connector(handler)
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=10))
    finally:
        await client.aclose()
    assert len(requests) == 1
    assert requests[0].url.params["datasetId"] == "DS00979"
    assert requests[0].url.params["resourceId"] == "RS00909"
    assert requests[0].url.params["top"] == "10"
    assert len(result.items) == 1
    item = result.items[0]
    assert item.identity.external_item_id == "1001"
    assert item.identity.canonical_url == _row()["url"]
    metadata = json.loads(item.snippet or "{}")
    assert metadata["registry_license"] == "CC BY 4.0"
    assert metadata["country"] == "Benin"
    assert metadata["deadline"] == "2027-03-31"
    assert metadata["required_attribution"].startswith("Source : World Bank Group")
    assert item.normalized_text is None
    assertions = WorldBankProcurementMetadataExtractor().extract(item)
    explicit = {row.field_path for row in assertions if row.assertions}
    assert {"opportunity.title", "opportunity.identifier", "application.deadline"} <= explicit
    category = next(row for row in assertions if row.field_path == "opportunity.category")
    assert category.status is AssertionStatus.INFERRED
    assert category.assertions[0].value == "TENDER"
    assert result.pagination is not None
    assert result.pagination.next_start_record_num == 1


@pytest.mark.asyncio
async def test_health_probe_validates_dataset_response() -> None:
    connector, client = _connector(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json"}, json={"count": 1, "data": [_row()]}
        )
    )
    try:
        result = await connector.check_health()
    finally:
        await client.aclose()
    assert result.content_type == "application/json"


@pytest.mark.asyncio
async def test_rejects_non_world_bank_notice_links() -> None:
    row = _row()
    row["url"] = "https://evil.example/procurement-detail/OP00001001"
    connector, client = _connector(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json"}, json={"count": 1, "data": [row]}
        )
    )
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=10))
    finally:
        await client.aclose()
    assert result.items == ()
