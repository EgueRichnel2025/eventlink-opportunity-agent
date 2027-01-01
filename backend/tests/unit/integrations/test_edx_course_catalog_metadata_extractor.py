"""Tests for evidence-bound edX course metadata extraction."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

import pytest

from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.edx_course_catalog_metadata_extractor import (
    EdXCourseCatalogMetadataExtractor,
)

NOW = datetime(2026, 12, 31, 18, 0, tzinfo=UTC)
COURSE_URL = "https://www.edx.org/learn/computer-science/harvard-university-cs50"


def make_source_item(
    *,
    connector_id: str = "edx-course-catalog-api-v1",
    title: str = "Introduction to Computer Science",
    metadata: dict[str, object] | None = None,
    snippet: str | None = None,
) -> SourceItem:
    source_id = new_entity_id()
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id=connector_id,
        original_url=COURSE_URL,
        retrieved_at=NOW,
    )
    if snippet is None and metadata is not None:
        snippet = json.dumps(metadata, ensure_ascii=False, sort_keys=True)
    return SourceItem(
        source_item_id=new_entity_id(),
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="course-v1:HarvardX+CS50+2026",
            canonical_url=COURSE_URL,
        ),
        provenance=provenance,
        content_fingerprint=hashlib.sha256(title.encode()).hexdigest(),
        retrieved_at=NOW,
        version=1,
        title=title,
        snippet=snippet,
        content_type="application/json",
    )


def by_path(assessments):
    return {item.field_path: item for item in assessments}


def test_extracts_only_whitelisted_structured_course_assertions() -> None:
    item = make_source_item(
        metadata={
            "provider": "edX",
            "course_key": "course-v1:HarvardX+CS50+2026",
            "organizations": ["Harvard University"],
            "sponsors": ["Example Foundation"],
            "subjects": ["Computer Science"],
            "level": "introductory",
            "official_course_url": COURSE_URL,
            "full_description": "This must not be extracted.",
        }
    )

    result = by_path(EdXCourseCatalogMetadataExtractor().extract(item, extracted_at=NOW))

    assert len(result) == 4
    assert result["opportunity.title"].value == item.title
    assert result["opportunity.organizer"].value == "Harvard University"
    assert result["opportunity.study_level"].value == "introductory"
    assert result["application.url"].value == COURSE_URL
    assert all(value.status is AssertionStatus.EXPLICIT for value in result.values())
    for assessment in result.values():
        assertion = assessment.assertions[0]
        assert assertion.source_item_id == item.source_item_id
        assert assertion.source_item_version == 1
        assert assertion.extracted_at == NOW
        assert assertion.evidence[0].source_item_version == 1
    assert (
        result["opportunity.organizer"].assertions[0].evidence[0].locator.locator
        == "/organizations"
    )
    assert (
        result["application.url"].assertions[0].evidence[0].locator.locator
        == "/official_course_url"
    )


def test_does_not_infer_an_organizer_from_sponsors_or_course_author_names() -> None:
    item = make_source_item(
        metadata={
            "sponsors": ["Sponsor Organization"],
            "level": "introductory",
            "official_course_url": COURSE_URL,
        }
    )
    result = by_path(EdXCourseCatalogMetadataExtractor().extract(item, extracted_at=NOW))

    assert result["opportunity.organizer"].status is AssertionStatus.MISSING
    assert result["opportunity.organizer"].reason == "provider_field_not_present"


def test_missing_or_invalid_json_never_removes_the_explicit_title() -> None:
    for snippet, expected_reason in (
        (None, "structured_metadata_unavailable"),
        ('{"organizations":', "structured_metadata_invalid"),
    ):
        item = make_source_item(snippet=snippet)
        result = by_path(EdXCourseCatalogMetadataExtractor().extract(item, extracted_at=NOW))
        assert result["opportunity.title"].status is AssertionStatus.EXPLICIT
        for key in ("opportunity.organizer", "opportunity.study_level", "application.url"):
            assert result[key].status is AssertionStatus.MISSING
            assert result[key].reason == expected_reason


def test_rejects_source_items_from_other_connectors() -> None:
    item = make_source_item(connector_id="grants-gov-api-v1")
    with pytest.raises(InvalidValueObject, match="edX Course Catalog"):
        EdXCourseCatalogMetadataExtractor().extract(item, extracted_at=NOW)


def test_timezone_naive_extraction_timestamp_is_rejected() -> None:
    item = make_source_item(metadata={"official_course_url": COURSE_URL})
    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        EdXCourseCatalogMetadataExtractor().extract(
            item, extracted_at=datetime(2026, 12, 31, 18, 0)
        )
