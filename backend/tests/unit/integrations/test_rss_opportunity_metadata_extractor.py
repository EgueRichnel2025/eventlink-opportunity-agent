"""Tests for conservative, evidence-bound RSS opportunity metadata extraction."""

import hashlib
from datetime import UTC, date, datetime

import pytest

from opportunity_agent.domain.assertions import AssertionStatus, EvidenceLocatorKind
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.rss_opportunity_metadata_extractor import (
    RssOpportunityMetadataExtractor,
)

NOW = datetime(2026, 12, 24, 8, 0, tzinfo=UTC)
ARTICLE_URL = "https://opportunitydesk.org/example-opportunity/"


def make_source_item(
    *,
    connector_id: str = "rss-atom-feed-v1",
    title: str | None = "African Research Fellowship 2027",
    body: str | None = None,
    version: int = 1,
    author_label: str | None = "Opportunity Desk",
) -> SourceItem:
    source_id = new_entity_id()
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id=connector_id,
        original_url="https://opportunitydesk.org/feed/",
        retrieved_at=NOW,
    )
    return SourceItem(
        source_item_id=new_entity_id(),
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="entry-2027-01",
            canonical_url=ARTICLE_URL,
        ),
        provenance=provenance,
        content_fingerprint=hashlib.sha256(f"rss-version-{version}".encode()).hexdigest(),
        retrieved_at=NOW,
        version=version,
        title=title,
        snippet=body[:500] if body else None,
        normalized_text=body,
        author_label=author_label,
        content_type="application/rss+xml",
    )


def by_path(assessments):
    return {assessment.field_path: assessment for assessment in assessments}


def test_extracts_explicit_rss_metadata_with_exact_versioned_evidence() -> None:
    body = (
        "The fellowship supports graduate researchers. "
        "Organizer: African Research Foundation. "
        "Who can apply: African graduate students enrolled at an accredited university. "
        "Application deadline: 31 January 2027. "
        "Official application: https://apply.example.org/fellowship"
    )
    item = make_source_item(body=body, version=4)

    assessments = by_path(RssOpportunityMetadataExtractor().extract(item, extracted_at=NOW))

    assert assessments["opportunity.title"].value == item.title
    assert assessments["opportunity.description"].value == body
    assert assessments["opportunity.organizer"].value == "African Research Foundation"
    assert assessments["eligibility.description"].value == (
        "African graduate students enrolled at an accredited university"
    )
    assert assessments["application.deadline"].value == date(2027, 1, 31)
    assert assessments["application.url"].value == "https://apply.example.org/fellowship"

    for assessment in assessments.values():
        if assessment.status is not AssertionStatus.EXPLICIT:
            continue
        assertion = assessment.assertions[0]
        assert assertion.source_item_id == item.source_item_id
        assert assertion.source_item_version == 4
        assert assertion.extracted_at == NOW
        evidence = assertion.evidence[0]
        assert evidence.source_item_id == item.source_item_id
        assert evidence.source_item_version == 4
        assert evidence.captured_at == NOW
        if assessment.field_path != "opportunity.title":
            assert evidence.locator.kind is EvidenceLocatorKind.TEXT_QUOTE
            assert evidence.locator.quote


def test_aggregator_author_is_not_misrepresented_as_the_opportunity_organizer() -> None:
    item = make_source_item(body="Applications are now open for a global fellowship.")

    assessments = by_path(RssOpportunityMetadataExtractor().extract(item, extracted_at=NOW))

    assert assessments["opportunity.organizer"].status is AssertionStatus.MISSING
    assert assessments["opportunity.organizer"].reason == "not_explicitly_stated_in_feed_item"


def test_ambiguous_dates_and_unlabelled_urls_remain_unknown() -> None:
    item = make_source_item(
        body=(
            "The opportunity is open to researchers. "
            "Deadline: 04/05/2027. "
            "More information: https://apply.example.org/form"
        )
    )

    assessments = by_path(RssOpportunityMetadataExtractor().extract(item, extracted_at=NOW))

    assert assessments["application.deadline"].status is AssertionStatus.MISSING
    assert assessments["application.deadline"].reason == "provider_date_unparseable"
    assert assessments["application.url"].status is AssertionStatus.MISSING
    assert assessments["eligibility.description"].status is AssertionStatus.MISSING


def test_missing_title_and_body_are_recorded_without_inference() -> None:
    item = make_source_item(title=None, body=None)

    assessments = by_path(RssOpportunityMetadataExtractor().extract(item, extracted_at=NOW))

    assert all(value.status is AssertionStatus.MISSING for value in assessments.values())
    assert assessments["opportunity.title"].reason == "source_title_unavailable"
    assert assessments["opportunity.description"].reason == "feed_description_unavailable"


def test_rejects_non_rss_source_items() -> None:
    item = make_source_item(connector_id="grants-gov-api-v1", body="Deadline: 31 January 2027")

    with pytest.raises(InvalidValueObject, match="RSS/Atom source item"):
        RssOpportunityMetadataExtractor().extract(item, extracted_at=NOW)


def test_extractor_requires_timezone_aware_timestamp() -> None:
    item = make_source_item(body="A short opportunity description.")

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        RssOpportunityMetadataExtractor().extract(item, extracted_at=datetime(2026, 12, 24, 8))


def test_extracts_organizer_from_explicit_organized_by_language() -> None:
    item = make_source_item(
        body="The fellowship is organized by African Research Foundation.",
    )

    assessments = by_path(RssOpportunityMetadataExtractor().extract(item, extracted_at=NOW))

    assert assessments["opportunity.organizer"].value == "African Research Foundation"
