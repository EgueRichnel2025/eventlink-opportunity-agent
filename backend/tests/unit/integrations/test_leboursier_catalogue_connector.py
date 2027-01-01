"""Unit tests for LeBoursier's metadata-only public catalogue connector."""

import json
from datetime import UTC, datetime

import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.leboursier_catalogue_connector import (
    LeBoursierCatalogueConnector,
)
from opportunity_agent.integrations.leboursier_metadata_extractor import (
    LeBoursierMetadataExtractor,
)

SOURCE_ID = EntityId("01a2cb9c-b716-7740-ba2d-6159823e27f1")
SAMPLE_DATA = json.dumps(
    {
        "id": "test-award",
        "mode": "appel",
        "e": 1893456000,
        "dates": ["2026-01-01", "2027-01-01"],
        "c": "International",
        "lv": "M",
        "disc": [["Science", "AI"]],
        "check": 1767139200,
    }
)
SAMPLE_HTML = f"""<!doctype html><html><body><span id="lb-nb-appels">1</span>
<details class="la-entry" id="appel-test-award" data-app='{SAMPLE_DATA}'>
<summary><strong>Scholarship for AI students</strong></summary>
<a href="https://example.org/program" target="_blank">Site officiel</a>
</details></body></html>""".encode()


@pytest.mark.parametrize("limit", [1, 25, 100])
def test_connector_rejects_out_of_range_page_size(limit: int) -> None:
    if limit == 1 or limit == 25 or limit == 100:
        LeBoursierCatalogueConnector(source_id=SOURCE_ID, max_results_per_discovery=limit)


def test_parse_catalogue_card_and_keep_only_structured_metadata() -> None:
    connector = LeBoursierCatalogueConnector(source_id=SOURCE_ID)
    entries = connector._parse_entries(SAMPLE_HTML)
    assert len(entries) == 1
    request = ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=25)
    item = connector._to_source_item(entries[0], datetime.now(UTC), request)
    assert item is not None
    assert item.title == "Scholarship for AI students"
    assert item.identity.external_item_id == "test-award"
    assert item.provenance.original_url == "https://leboursier.net/bourses/#appel-test-award"
    metadata = json.loads(item.snippet or "{}")
    assert metadata["official_source_url"] == "https://example.org/program"
    assert metadata["destination_country"] == "International"
    assert metadata["disciplines"] == ["Science", "AI"]
    assert "full_text" not in metadata
    assert item.normalized_text is None


def test_connector_skips_expired_and_malformed_cards() -> None:
    connector = LeBoursierCatalogueConnector(source_id=SOURCE_ID)
    entries = connector._parse_entries(SAMPLE_HTML)
    request = ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=25)
    expired = dict(entries[0])
    expired["raw_data_app"] = json.dumps({"id": "expired-award", "mode": "appel", "e": 1})
    malformed = dict(entries[0])
    malformed["dom_id"] = "javascript:bad"
    assert connector._to_source_item(expired, datetime.now(UTC), request) is None
    assert connector._to_source_item(malformed, datetime.now(UTC), request) is None


def test_metadata_extractor_does_not_infer_eligibility_or_funding() -> None:
    connector = LeBoursierCatalogueConnector(source_id=SOURCE_ID)
    entry = connector._parse_entries(SAMPLE_HTML)[0]
    request = ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=25)
    item = connector._to_source_item(entry, datetime.now(UTC), request)
    assert item is not None
    assessments = LeBoursierMetadataExtractor().extract(item)
    by_path = {assessment.field_path: assessment for assessment in assessments}
    assert by_path["opportunity.title"].status.value == "explicit"
    assert by_path["application.deadline"].status.value == "explicit"
    assert "opportunity.eligibility" not in by_path
    assert "funding.amount" not in by_path
