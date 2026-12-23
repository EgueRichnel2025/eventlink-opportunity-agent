"""Tests for source-versioned Grants.gov structured metadata extraction."""

import hashlib
import json
from datetime import UTC, date, datetime

import pytest

from opportunity_agent.domain.assertions import AssertionStatus, FieldAssertionAssessment
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    SourceIdentity,
)
from opportunity_agent.domain.source_items.value_objects.source_provenance import (
    SourceProvenance,
)
from opportunity_agent.integrations.grants_gov_metadata_extractor import (
    GrantsGovMetadataExtractor,
)

NOW = datetime(2026, 12, 23, 7, 30, tzinfo=UTC)
DETAIL_URL = "https://www.grants.gov/search-results-detail/123456"


def make_source_item(
    *,
    connector_id: str = "grants-gov-api-v1",
    title: str | None = "Research opportunity for early-career scientists",
    metadata: dict[str, object] | None = None,
    snippet: str | None = None,
    version: int = 1,
) -> SourceItem:
    source_id = new_entity_id()
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id=connector_id,
        original_url=DETAIL_URL,
        retrieved_at=NOW,
    )
    if snippet is None and metadata is not None:
        snippet = json.dumps(metadata, ensure_ascii=False, sort_keys=True)
    return SourceItem(
        source_item_id=new_entity_id(),
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="123456",
            canonical_url=DETAIL_URL,
        ),
        provenance=provenance,
        content_fingerprint=hashlib.sha256(f"version-{version}".encode()).hexdigest(),
        retrieved_at=NOW,
        version=version,
        title=title,
        snippet=snippet,
        content_type="application/json",
    )


def by_path(
    assessments: tuple[FieldAssertionAssessment, ...],
) -> dict[str, FieldAssertionAssessment]:
    return {assessment.field_path: assessment for assessment in assessments}


def test_extracts_whitelisted_grants_gov_fields_with_exact_source_evidence() -> None:
    item = make_source_item(
        version=3,
        metadata={
            "opportunity_number": "DOE-FOA-2027-01",
            "agency_name": "Department of Energy",
            "opportunity_status": "posted",
            "open_date": "12/23/2026",
            "close_date": "01/15/2027",
            "applicant_types": ["Individuals", "Nonprofits"],
            "eligibility_text": "International applicants may apply.",
            "funding_instruments": ["Grant"],
            "funding_categories": ["Energy"],
            "award_floor": "$5,000",
            "award_ceiling": "$50,000",
            "cost_sharing": False,
            "official_detail_url": DETAIL_URL,
        },
    )

    assessments = by_path(GrantsGovMetadataExtractor().extract(item, extracted_at=NOW))

    assert len(assessments) == 13
    assert assessments["opportunity.title"].value == item.title
    assert assessments["opportunity.identifier"].value == "DOE-FOA-2027-01"
    assert assessments["opportunity.organizer"].value == "Department of Energy"
    assert assessments["opportunity.status"].value == "posted"
    assert assessments["application.open_date"].value == date(2026, 12, 23)
    assert assessments["application.deadline"].value == date(2027, 1, 15)
    assert assessments["eligibility.applicant_types"].value == (
        "Individuals",
        "Nonprofits",
    )
    assert assessments["eligibility.description"].value == "International applicants may apply."
    assert assessments["funding.instruments"].value == ("Grant",)
    assert assessments["funding.categories"].value == ("Energy",)
    assert assessments["funding.award_floor"].value == "$5,000"
    assert assessments["funding.award_ceiling"].value == "$50,000"
    assert assessments["funding.cost_sharing"].value is False

    for assessment in assessments.values():
        assert assessment.status is AssertionStatus.EXPLICIT
        assert len(assessment.assertions) == 1
        assertion = assessment.assertions[0]
        assert assertion.source_item_id == item.source_item_id
        assert assertion.source_item_version == 3
        assert assertion.status is AssertionStatus.EXPLICIT
        assert assertion.confidence == 1
        assert assertion.extracted_at == NOW
        assert len(assertion.evidence) == 1
        evidence = assertion.evidence[0]
        assert evidence.source_item_id == item.source_item_id
        assert evidence.source_item_version == 3
        assert evidence.captured_at == NOW


def test_missing_metadata_is_explicit_and_does_not_remove_a_valid_title() -> None:
    item = make_source_item(title="A real title", snippet=None)

    assessments = by_path(GrantsGovMetadataExtractor().extract(item, extracted_at=NOW))

    assert assessments["opportunity.title"].status is AssertionStatus.EXPLICIT
    assert assessments["opportunity.title"].value == "A real title"
    for field_path, assessment in assessments.items():
        if field_path == "opportunity.title":
            continue
        assert assessment.status is AssertionStatus.MISSING
        assert assessment.value is None
        assert assessment.reason == "structured_metadata_unavailable"


def test_invalid_metadata_json_is_not_guessed_or_partially_parsed() -> None:
    item = make_source_item(snippet='{"close_date": "01/15/2027"')

    assessments = by_path(GrantsGovMetadataExtractor().extract(item, extracted_at=NOW))

    assert assessments["opportunity.title"].status is AssertionStatus.EXPLICIT
    assert assessments["application.deadline"].status is AssertionStatus.MISSING
    assert assessments["application.deadline"].reason == "structured_metadata_invalid"


def test_unparseable_provider_dates_remain_missing_with_a_specific_reason() -> None:
    item = make_source_item(metadata={"close_date": "next Friday"})

    assessments = by_path(GrantsGovMetadataExtractor().extract(item, extracted_at=NOW))

    deadline = assessments["application.deadline"]
    assert deadline.status is AssertionStatus.MISSING
    assert deadline.value is None
    assert deadline.reason == "provider_date_unparseable"


def test_empty_or_malformed_arrays_are_not_treated_as_asserted_values() -> None:
    item = make_source_item(
        metadata={
            "applicant_types": [],
            "funding_instruments": ["Grant", 7],
            "funding_categories": ["Energy"],
        }
    )

    assessments = by_path(GrantsGovMetadataExtractor().extract(item, extracted_at=NOW))

    assert assessments["eligibility.applicant_types"].status is AssertionStatus.MISSING
    assert assessments["funding.instruments"].status is AssertionStatus.MISSING
    assert assessments["funding.categories"].value == ("Energy",)


def test_extractor_rejects_source_items_from_another_connector() -> None:
    item = make_source_item(connector_id="rss-feed-v1", metadata={"close_date": "01/15/2027"})

    with pytest.raises(InvalidValueObject, match="Grants.gov source item"):
        GrantsGovMetadataExtractor().extract(item, extracted_at=NOW)


def test_extractor_rejects_naive_extraction_time_when_evidence_is_created() -> None:
    item = make_source_item(metadata={"close_date": "01/15/2027"})

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        GrantsGovMetadataExtractor().extract(item, extracted_at=datetime(2026, 12, 23, 7, 30))
