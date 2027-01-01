"""Tests for deterministic Himalayas metadata assertion extraction."""

from __future__ import annotations

import json

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.himalayas_metadata_extractor import HimalayasMetadataExtractor
from opportunity_agent.integrations.himalayas_remote_jobs_api_connector import (
    HimalayasRemoteJobsApiConnector,
)


@pytest.mark.asyncio
async def test_extractor_avoids_inventing_canonical_fields() -> None:
    record = {
        "guid": "https://himalayas.app/companies/example-co/jobs/data-intern",
        "title": "Data Intern",
        "companyName": "Example Co",
        "companySlug": "example-co",
        "employmentType": "Intern",
        "seniority": "Entry-level",
        "locationRestrictions": ["Benin"],
        "timezoneRestrictions": ["UTC+1"],
        "categories": ["Data"],
        "parentCategories": ["Technology"],
        "minSalary": 700,
        "maxSalary": 900,
        "currency": "USD",
        "salaryPeriod": "month",
        "pubDate": "2026-12-30T10:00:00Z",
        "expiryDate": "2027-01-30T00:00:00Z",
        "applicationLink": "https://apply.example.test/data-intern",
        "description": "not retained",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/jobs/api/search":
            return httpx.Response(
                200, headers={"content-type": "application/json"}, json={"jobs": [record]}
            )
        return httpx.Response(
            200, headers={"content-type": "application/json"}, json={"job": record}
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    connector = HimalayasRemoteJobsApiConnector(
        source_id=new_entity_id(), minimum_request_interval_seconds=0, http_client=client
    )
    try:
        result = await connector.discover(
            ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=20)
        )
    finally:
        await client.aclose()

    item = result.items[0]
    assessments = HimalayasMetadataExtractor().extract(item)
    by_path = {assessment.field_path: assessment for assessment in assessments}
    assert set(by_path) == {
        "opportunity.title",
        "opportunity.identifier",
        "opportunity.organizer",
        "application.url",
    }
    assert all(item.status is AssertionStatus.EXPLICIT for item in by_path.values())
    assert by_path["opportunity.title"].assertions[0].value == "Data Intern"
    assert by_path["opportunity.identifier"].assertions[0].value == "example-co/data-intern"
    assert by_path["opportunity.organizer"].assertions[0].value == "Example Co"
    assert by_path["application.url"].assertions[0].value == (
        "https://apply.example.test/data-intern"
    )
    metadata = json.loads(item.snippet or "{}")
    assert metadata["scheduled_expiry"] == "2027-01-30T00:00:00+00:00"
    assert "deadline" not in by_path
    assert "opportunity.salary" not in by_path
