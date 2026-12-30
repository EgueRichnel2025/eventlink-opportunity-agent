"""Evidence tests for EU Funding & Tenders structured search metadata."""

import json
from datetime import UTC, date, datetime

import pytest

from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.eu_funding_tenders_metadata_extractor import (
    EUFundingTendersMetadataExtractor,
)


def make_source_item() -> SourceItem:
    source_id = new_entity_id()
    retrieved_at = datetime(2026, 12, 27, tzinfo=UTC)
    url = (
        "https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/"
        "opportunities/topic-details/HORIZON-CL4-2027-01-01"
    )
    metadata = {
        "topic_identifier": "HORIZON-CL4-2027-01-01",
        "organizer": "European Commission",
        "status_code": "31094501",
        "call_identifier": "HORIZON-CL4-2027-01",
        "framework_programme": "43108390",
        "types_of_action": ["HORIZON Research and Innovation Actions"],
        "start_date": "2027-02-15T00:00:00.000+0000",
        "deadline_date": "2027-06-30T17:00:00.000+0000",
        "required_attribution": "European Commission Funding & Tenders Portal",
    }
    return SourceItem.create(
        identity=SourceIdentity(source_id=source_id, external_item_id="HORIZON-CL4-2027-01-01"),
        provenance=SourceProvenance(
            source_id=source_id,
            connector_id="eu-funding-tenders-api-v1",
            original_url=url,
            retrieved_at=retrieved_at,
        ),
        content_fingerprint="a" * 64,
        title="AI research call",
        snippet=json.dumps(metadata),
        content_type="application/json",
    )


def test_extracts_only_explicit_values_with_versioned_json_pointer_evidence() -> None:
    source_item = make_source_item()
    extractor = EUFundingTendersMetadataExtractor()

    assessments = extractor.extract(
        source_item,
        extracted_at=datetime(2026, 12, 27, 13, 0, tzinfo=UTC),
    )
    by_path = {assessment.field_path: assessment for assessment in assessments}

    assert extractor.analyzer_version == "eu-funding-tenders-structured-metadata-v1"
    assert by_path["opportunity.title"].status is AssertionStatus.EXPLICIT
    assert by_path["opportunity.identifier"].assertions[0].value == "HORIZON-CL4-2027-01-01"
    assert by_path["opportunity.organizer"].assertions[0].value == "European Commission"
    assert by_path["application.open_date"].assertions[0].value == date(2027, 2, 15)
    assert by_path["application.deadline"].assertions[0].value == date(2027, 6, 30)
    evidence = by_path["application.deadline"].assertions[0].evidence[0]
    assert evidence.source_item_id == source_item.source_item_id
    assert evidence.source_item_version == source_item.version
    assert evidence.locator.locator == "/deadline_date"


def test_missing_eligibility_and_funding_data_remain_missing() -> None:
    assessments = EUFundingTendersMetadataExtractor().extract(make_source_item())
    by_path = {assessment.field_path: assessment for assessment in assessments}

    for path in (
        "eligibility.applicant_types",
        "eligibility.description",
        "funding.instruments",
        "funding.categories",
        "funding.award_floor",
        "funding.award_ceiling",
    ):
        assert by_path[path].status is AssertionStatus.MISSING
        assert by_path[path].reason == "provider_field_not_present"


def test_extractor_rejects_source_items_from_another_connector() -> None:
    source_item = make_source_item()
    wrong_source = SourceItem.create(
        identity=SourceIdentity(source_id=source_item.identity.source_id, external_item_id="wrong"),
        provenance=SourceProvenance(
            source_id=source_item.identity.source_id,
            connector_id="grants-gov-api-v1",
            original_url=source_item.provenance.original_url,
            retrieved_at=source_item.retrieved_at,
        ),
        content_fingerprint="b" * 64,
        title="A title",
        content_type="application/json",
    )
    with pytest.raises(InvalidValueObject, match="EU Funding & Tenders"):
        EUFundingTendersMetadataExtractor().extract(wrong_source)
