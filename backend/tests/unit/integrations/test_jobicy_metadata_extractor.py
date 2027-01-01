"""Evidence-bound tests for Jobicy structured metadata extraction."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

import pytest

from opportunity_agent.domain.assertions import AssertionStatus, EvidenceLocatorKind
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.jobicy_metadata_extractor import JobicyMetadataExtractor

NOW = datetime(2026, 12, 31, 9, 0, tzinfo=UTC)


def make_item(
    *, metadata: dict[str, object] | None = None, connector_id: str = "jobicy-public-jobs-api-v1"
):
    source_id = new_entity_id()
    url = "https://jobicy.com/jobs/173747-software-engineer"
    return SourceItem.create(
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="173747",
            canonical_url=url,
        ),
        provenance=SourceProvenance(
            source_id=source_id,
            connector_id=connector_id,
            original_url=url,
            retrieved_at=NOW,
        ),
        content_fingerprint=hashlib.sha256(b"jobicy-version-one").hexdigest(),
        title="Software Engineer",
        snippet=json.dumps(metadata or {}, ensure_ascii=False),
        content_type="application/json",
    )


def test_extracts_only_explicit_job_identity_employer_title_and_excerpt():
    item = make_item(
        metadata={
            "provider_job_id": 173747,
            "employer": "Example Remote Inc.",
            "excerpt": "Build reliable systems with Python.",
            "geographic_eligibility": "USA",
            "scheduled_expiry": "2027-01-30T23:59:59+00:00",
            "salary_min": 50000,
            "salary_currency": "USD",
        }
    )

    assessments = {
        assessment.field_path: assessment
        for assessment in JobicyMetadataExtractor().extract(item, extracted_at=NOW)
    }

    assert set(assessments) == {
        "opportunity.title",
        "opportunity.identifier",
        "opportunity.organizer",
        "opportunity.description",
    }
    assert assessments["opportunity.title"].value == "Software Engineer"
    assert assessments["opportunity.identifier"].value == "173747"
    assert assessments["opportunity.organizer"].value == "Example Remote Inc."
    assert assessments["opportunity.description"].value == "Build reliable systems with Python."

    for assessment in assessments.values():
        assert assessment.status is AssertionStatus.EXPLICIT
        assertion = assessment.assertions[0]
        assert assertion.source_item_id == item.source_item_id
        assert assertion.source_item_version == item.version
        assert assertion.extracted_at == NOW
        assert len(assertion.evidence) == 1

    assert (
        assessments["opportunity.identifier"].assertions[0].evidence[0].locator.kind
        is EvidenceLocatorKind.JSON_POINTER
    )
    assert (
        assessments["opportunity.title"].assertions[0].evidence[0].locator.kind
        is EvidenceLocatorKind.STRUCTURED_FIELD
    )


def test_does_not_infer_beninese_eligibility_or_deadline_from_geo_or_expiry():
    item = make_item(
        metadata={
            "provider_job_id": 173747,
            "employer": "Example Remote Inc.",
            "geographic_eligibility": "USA",
            "scheduled_expiry": "2027-01-30T23:59:59+00:00",
        }
    )

    assessments = {
        assessment.field_path: assessment
        for assessment in JobicyMetadataExtractor().extract(item, extracted_at=NOW)
    }

    assert "eligibility.description" not in assessments
    assert "application.deadline" not in assessments


def test_rejects_source_items_from_another_connector():
    item = make_item(connector_id="rss-atom-feed-v1")
    with pytest.raises(InvalidValueObject):
        JobicyMetadataExtractor().extract(item, extracted_at=NOW)
