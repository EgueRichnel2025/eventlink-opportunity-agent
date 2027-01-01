from __future__ import annotations

import asyncio
from uuid import uuid4

import httpx

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.jubajobs_metadata_extractor import JubaJobsMetadataExtractor
from opportunity_agent.integrations.jubajobs_rss_connector import JubaJobsFeedConnector


def test_extractor_asserts_only_feed_category_and_explicit_closing_date() -> None:
    xml = """<?xml version='1.0'?>
    <rss version='2.0'><channel><item>
      <title>Master Scholarship 2027</title>
      <link>https://jubajobs.com/listings/401</link>
      <guid>https://jubajobs.com/listings/401</guid>
      <description>PTDF · United Kingdom, Germany · Closes 2027-02-10</description>
      <category>Scholarship</category>
    </item></channel></rss>"""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, headers={"content-type": "application/rss+xml"}, text=xml, request=request
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    connector = JubaJobsFeedConnector(
        source_id=EntityId(uuid4()), feed_type="opportunities", http_client=client
    )

    async def discover():
        try:
            return await connector.discover(
                ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=5)
            )
        finally:
            await client.aclose()

    item = asyncio.run(discover()).items[0]
    assessments = JubaJobsMetadataExtractor().extract(item)
    values = {
        assessment.field_path: assessment.assertions[0].value
        for assessment in assessments
        if assessment.assertions
    }
    assert values["opportunity.title"] == "Master Scholarship 2027"
    assert values["opportunity.category"] == "Scholarship"
    assert values["application.deadline"].isoformat() == "2027-02-10"
    assert "JubaJobs category" not in values["opportunity.description"]
    assert "eligible applicants" not in values.get("eligibility.description", "")
