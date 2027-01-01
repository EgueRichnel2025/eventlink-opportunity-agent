from __future__ import annotations

import asyncio
import json
from uuid import uuid4

import httpx

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.jubajobs_rss_connector import (
    CONNECTOR_IDS,
    FEED_URLS,
    JubaJobsFeedConnector,
)


def _run_discovery(feed_type: str, xml: str, url: str | None = None):
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            headers={"content-type": "application/rss+xml; charset=utf-8"},
            text=xml,
            request=request,
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    connector = JubaJobsFeedConnector(
        source_id=EntityId(uuid4()),
        feed_type=feed_type,
        http_client=client,
    )
    if url is not None:
        connector._feed_url = url

    async def execute():
        try:
            result = await connector.discover(
                ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10)
            )
            return result
        finally:
            await client.aclose()

    result = asyncio.run(execute())
    return result, requests


def test_fixed_feed_endpoints_have_distinct_connector_identities() -> None:
    assert set(FEED_URLS) == {"jobs", "tenders", "opportunities"}
    assert len(set(FEED_URLS.values())) == 3
    assert len(set(CONNECTOR_IDS.values())) == 3
    for feed_type, url in FEED_URLS.items():
        assert url.startswith("https://jubajobs.com/feed/")
        assert CONNECTOR_IDS[feed_type].startswith("jubajobs-")


def test_jobs_feed_persists_provider_attribution_employer_location_and_close_date() -> None:
    xml = """<?xml version='1.0'?>
    <rss version='2.0'><channel>
      <title>JubaJobs jobs</title>
      <item><title>Monitoring Officer</title>
        <link>https://jubajobs.com/listings/321</link>
        <guid>https://jubajobs.com/listings/321</guid>
        <description>UNICEF · Juba, SS · Closes 2027-02-14</description>
        <category>Health</category><pubDate>Thu, 31 Dec 2026 00:00:00 GMT</pubDate>
      </item>
    </channel></rss>"""
    result, requests = _run_discovery("jobs", xml)
    assert len(requests) == 1
    assert str(requests[0].url) == FEED_URLS["jobs"]
    item = result.items[0]
    metadata = json.loads(item.snippet or "{}")
    assert item.provenance.connector_id == CONNECTOR_IDS["jobs"]
    assert item.author_label == "UNICEF"
    assert metadata["provider"] == "JubaJobs"
    assert metadata["required_attribution"].startswith("Source : JubaJobs.")
    assert metadata["location"] == "Juba, SS"
    assert metadata["employer"] == "UNICEF"
    assert metadata["close_date"] == "2027-02-14"
    assert item.identity.canonical_url == "https://jubajobs.com/listings/321"
    assert item.normalized_text and item.normalized_text.endswith("JubaJobs category: Health")


def test_opportunities_feed_does_not_infer_employer_from_a_location() -> None:
    xml = """<?xml version='1.0'?>
    <rss version='2.0'><channel><item>
      <title>AfricaTech Prize 2027</title>
      <link>https://jubajobs.com/listings/322</link>
      <guid>https://jubajobs.com/listings/322</guid>
      <description>Paris, France · Closes 2027-02-10</description>
      <category>Grant &amp; Competition</category>
    </item></channel></rss>"""
    result, _ = _run_discovery("opportunities", xml)
    item = result.items[0]
    metadata = json.loads(item.snippet or "{}")
    assert item.author_label is None
    assert metadata["location"] == "Paris, France"
    assert metadata["employer"] is None
    assert metadata["source_category"] == "Grant & Competition"


def test_feed_items_with_off_provider_listing_urls_are_discarded() -> None:
    xml = """<?xml version='1.0'?>
    <rss version='2.0'><channel><item>
      <title>Unexpected external item</title>
      <link>https://other.example/listings/3</link>
      <guid>https://other.example/listings/3</guid>
      <description>Unknown</description><category>Jobs</category>
    </item></channel></rss>"""
    result, _ = _run_discovery("jobs", xml)
    assert result.items == ()


def test_jubajobs_rejects_same_host_urls_that_are_not_listing_pages() -> None:
    xml = """<?xml version='1.0'?>
    <rss version='2.0'><channel><item>
      <title>Unexpected page</title>
      <link>https://jubajobs.com/partners</link>
      <guid>https://jubajobs.com/partners</guid>
      <description>Partner page</description><category>Other</category>
    </item></channel></rss>"""
    result, _ = _run_discovery("jobs", xml)
    assert result.items == ()


def test_jobs_without_rss_category_still_keep_provider_metadata_and_attribution() -> None:
    xml = """<?xml version='1.0'?>
    <rss version='2.0'><channel><item>
      <title>Property Management Assistant</title>
      <link>https://jubajobs.com/listings/501</link>
      <guid>https://jubajobs.com/listings/501</guid>
      <description>United Nations Secretariat · Juba, SS · Closes 2027-01-14</description>
      <pubDate>Thu, 31 Dec 2026 00:00:00 GMT</pubDate>
    </item></channel></rss>"""
    result, _ = _run_discovery("jobs", xml)
    item = result.items[0]
    metadata = json.loads(item.snippet or "{}")
    assert item.author_label == "United Nations Secretariat"
    assert metadata["provider"] == "JubaJobs"
    assert metadata["required_attribution"]
    assert metadata["source_category"] is None
    assert metadata["close_date"] == "2027-01-14"
    assert item.normalized_text is not None
    assert "JubaJobs category:" not in item.normalized_text
