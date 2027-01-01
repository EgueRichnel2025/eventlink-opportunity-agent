"""Offline tests for The Stack's public commercial-use jobs API connector."""

import json

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.the_stack_jobs_api_connector import TheStackJobsApiConnector
from opportunity_agent.integrations.the_stack_metadata_extractor import TheStackMetadataExtractor


def _row() -> dict[str, object]:
    return {
        "title": "Machine Learning Engineer",
        "organization": "Example AI",
        "country": "Germany",
        "location": "Berlin, DE",
        "job_url": "https://careers.example.org/jobs/123",
        "slug": "machine-learning-engineer-example-ai",
        "remote": "hybrid",
        "visa_sponsorship": "true",
        "date_posted": "2026-12-30T22:30:38+00:00",
        "employment_type": "full_time",
    }


def _connector(handler):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=False, trust_env=False
    )
    return TheStackJobsApiConnector(source_id=new_entity_id(), http_client=client), client


@pytest.mark.asyncio
async def test_discovery_preserves_required_attribution_listing_and_application_links() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            headers={"content-type": "application/json", "content-range": "0-0/1"},
            json=[_row()],
        )

    connector, client = _connector(handler)
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=10))
    finally:
        await client.aclose()
    assert len(requests) == 1
    assert requests[0].headers["apikey"]
    assert requests[0].headers["prefer"] == "count=exact"
    assert len(result.items) == 1
    item = result.items[0]
    assert item.identity.external_item_id == "machine-learning-engineer-example-ai"
    assert (
        item.identity.canonical_url
        == "https://jobs.trythestack.co/jobs/machine-learning-engineer-example-ai"
    )
    metadata = json.loads(item.snippet or "{}")
    assert metadata["required_attribution"] == "Jobs from The Stack — https://jobs.trythestack.co"
    assert metadata["employer_application_url"] == "https://careers.example.org/jobs/123"
    assert metadata["visa_sponsorship"] is True
    assert item.normalized_text is None
    assertions = TheStackMetadataExtractor().extract(item)
    explicit = {row.field_path for row in assertions if row.assertions}
    assert {"opportunity.title", "opportunity.organizer", "application.url"} <= explicit
    category = next(row for row in assertions if row.field_path == "opportunity.category")
    assert category.status is AssertionStatus.INFERRED
    assert category.assertions[0].value == "JOB"


@pytest.mark.asyncio
async def test_rejects_invalid_content_range() -> None:
    connector, client = _connector(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json", "content-range": "*/*"}, json=[]
        )
    )
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
        assert captured.value.code == "THE_STACK_CONTENT_RANGE_INVALID"
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_skips_invalid_employer_application_url() -> None:
    row = _row()
    row["job_url"] = "javascript:alert(1)"
    connector, client = _connector(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json", "content-range": "0-0/1"}, json=[row]
        )
    )
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=10))
    finally:
        await client.aclose()
    assert result.items == ()
