"""Tests for metadata-only Opportunities for Africans RSS ingestion."""

import json
from datetime import UTC, datetime

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.opportunities_for_africans_feed_connector import (
    OpportunitiesForAfricansFeedConnector,
)


def rss_page(start: int, count: int) -> bytes:
    items = []
    for number in range(start, start + count):
        categories = (
            "<category><![CDATA[Contests]]></category>"
            if number == 1
            else "<category>Masters</category><category>PHD</category>"
            "<category>Scholarships</category>"
        )
        items.append(
            f"<item><guid>https://www.opportunitiesforafricans.com/?p={number}</guid>"
            f"<title>Opportunity {number}</title>"
            f"<link>https://www.opportunitiesforafricans.com/opportunity-{number}/</link>"
            f"{categories}"
            f"<description><![CDATA[PRIVATE_DESCRIPTION_MARKER {number}]]></description>"
            f"<pubDate>Thu, 31 Dec 2026 14:00:16 +0000</pubDate></item>"
        )
    return (
        '<rss version="2.0"><channel><title>Opportunities for Africans</title>'
        + "".join(items)
        + "</channel></rss>"
    ).encode()


@pytest.mark.asyncio
async def test_discovery_paginates_and_persists_metadata_only() -> None:
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        page = int(request.url.params.get("paged", "1"))
        return httpx.Response(
            200,
            headers={"content-type": "application/rss+xml; charset=UTF-8"},
            content=rss_page((page - 1) * 10 + 1, 10),
        )

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        trust_env=False,
    )
    connector = OpportunitiesForAfricansFeedConnector(
        source_id=new_entity_id(),
        max_results_per_discovery=25,
        http_client=client,
    )
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=15))
    finally:
        await client.aclose()

    assert len(result.items) == 15
    assert len(requests) == 2
    assert "paged=2" in requests[1]
    first = result.items[0]
    metadata = json.loads(first.snippet or "{}")
    assert first.title == "Opportunity 1"
    assert first.identity.external_item_id == "https://www.opportunitiesforafricans.com/?p=1"
    assert first.identity.canonical_url == "https://www.opportunitiesforafricans.com/opportunity-1/"
    assert first.published_at == datetime(2026, 12, 31, 14, 0, 16, tzinfo=UTC)
    assert first.normalized_text is None
    assert "PRIVATE_DESCRIPTION_MARKER" not in (first.snippet or "")
    assert metadata["provider"] == "Opportunities for Africans"
    assert metadata["source_post_id"] == "1"
    assert metadata["primary_category"] == "Contests"
    assert metadata["source_category"] == "Contests"
    assert metadata["required_attribution"].startswith("Source : Opportunities for Africans.")
    second_metadata = json.loads(result.items[1].snippet or "{}")
    assert second_metadata["primary_category"] == "Scholarships"
    assert first.provenance.connector_id == "opportunities-for-africans-rss-v1"


@pytest.mark.asyncio
async def test_discovery_rejects_article_links_outside_publisher_domain() -> None:
    xml = b"""<rss version='2.0'><channel><title>OFA</title>
      <item><guid>post-1</guid><title>Foreign Link</title>
      <link>https://example.com/not-ofa/</link><category>Scholarships</category></item>
      </channel></rss>"""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "application/rss+xml"}, content=xml)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    connector = OpportunitiesForAfricansFeedConnector(source_id=new_entity_id(), http_client=client)
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=5))
    finally:
        await client.aclose()

    assert result.items == ()
