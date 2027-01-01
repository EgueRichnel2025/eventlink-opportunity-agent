"""Tests for evidence-bound Grants.watch registry metadata extraction."""

import hashlib
import json
from datetime import UTC, datetime

from opportunity_agent.domain.assertions import AssertionStatus, FieldAssertionAssessment
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.grants_watch_metadata_extractor import (
    GrantsWatchMetadataExtractor,
)

NOW = datetime(2027, 1, 1, 1, 0, tzinfo=UTC)


def make_item(metadata: dict[str, object]) -> SourceItem:
    source_id = new_entity_id()
    url = "https://grants.watch/programs/example"
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id="grants-watch-funding-api-v2",
        original_url=url,
        retrieved_at=NOW,
    )
    return SourceItem(
        source_item_id=new_entity_id(),
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="example",
            canonical_url=url,
        ),
        provenance=provenance,
        content_fingerprint=hashlib.sha256(b"grants-watch-test").hexdigest(),
        retrieved_at=NOW,
        version=1,
        title="Example funding call",
        snippet=json.dumps(metadata, ensure_ascii=False),
        content_type="application/json",
    )


def by_path(
    assessments: tuple[FieldAssertionAssessment, ...],
) -> dict[str, FieldAssertionAssessment]:
    return {item.field_path: item for item in assessments}


def test_eligibility_list_is_normalized_to_shared_description_string() -> None:
    item = make_item(
        {
            "eligibility": [
                "Individuals and informal teams may apply.",
                "For-profit companies are not eligible.",
            ]
        }
    )

    eligibility = by_path(GrantsWatchMetadataExtractor().extract(item, extracted_at=NOW))[
        "eligibility.description"
    ]

    assert eligibility.status is AssertionStatus.EXPLICIT
    assert eligibility.value == (
        "Individuals and informal teams may apply.; For-profit companies are not eligible."
    )
    assert type(eligibility.value) is str
    assertion = eligibility.assertions[0]
    assert assertion.analyzer_version == "grants-watch-registry-metadata-v2"
    assert assertion.evidence[0].observed_value == json.dumps(
        [
            "Individuals and informal teams may apply.",
            "For-profit companies are not eligible.",
        ],
        ensure_ascii=False,
    )


def test_eligibility_string_is_preserved_and_empty_or_malformed_lists_stay_missing() -> None:
    string_item = make_item({"eligibility": "Open to individual researchers."})
    string_result = by_path(GrantsWatchMetadataExtractor().extract(string_item, extracted_at=NOW))[
        "eligibility.description"
    ]
    assert string_result.value == "Open to individual researchers."

    empty_item = make_item({"eligibility": []})
    empty_result = by_path(GrantsWatchMetadataExtractor().extract(empty_item, extracted_at=NOW))[
        "eligibility.description"
    ]
    assert empty_result.status is AssertionStatus.MISSING

    malformed_item = make_item({"eligibility": ["Students may apply.", 17]})
    malformed_result = by_path(
        GrantsWatchMetadataExtractor().extract(malformed_item, extracted_at=NOW)
    )["eligibility.description"]
    assert malformed_result.status is AssertionStatus.MISSING
