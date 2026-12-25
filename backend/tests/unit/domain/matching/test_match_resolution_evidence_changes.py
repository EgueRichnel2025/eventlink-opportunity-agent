"""Tests for durable source-evidence change notifications."""

from datetime import UTC, datetime, timedelta

import pytest

from opportunity_agent.domain.matching import MatchResolutionEvidenceChange
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 25, 23, 0, tzinfo=UTC)


def make_event() -> MatchResolutionEvidenceChange:
    return MatchResolutionEvidenceChange.create(
        source_item_id=new_entity_id(),
        source_item_version=4,
        analyzer_version="extractor-v2",
        prompt_version="deterministic-v1",
        schema_version="assertions-v3",
        occurred_at=NOW,
    )


def test_evidence_change_event_preserves_exact_source_snapshot_and_extractor_versions() -> None:
    event = make_event()

    assert event.source_item_version == 4
    assert event.analyzer_version == "extractor-v2"
    assert event.prompt_version == "deterministic-v1"
    assert event.schema_version == "assertions-v3"
    assert event.processed_at is None


def test_event_processing_is_immutable_and_idempotent() -> None:
    event = make_event()

    processed = event.mark_processed(at=NOW + timedelta(seconds=5))
    duplicate = processed.mark_processed(at=NOW + timedelta(seconds=10))

    assert event.processed_at is None
    assert processed.processed_at == NOW + timedelta(seconds=5)
    assert duplicate is processed


def test_event_rejects_nonpositive_source_version_and_naive_time() -> None:
    with pytest.raises(InvalidValueObject, match="positive"):
        MatchResolutionEvidenceChange.create(
            source_item_id=new_entity_id(),
            source_item_version=0,
            analyzer_version="extractor-v1",
            prompt_version="prompt-v1",
            schema_version="schema-v1",
            occurred_at=NOW,
        )

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        MatchResolutionEvidenceChange.create(
            source_item_id=new_entity_id(),
            source_item_version=1,
            analyzer_version="extractor-v1",
            prompt_version="prompt-v1",
            schema_version="schema-v1",
            occurred_at=datetime(2026, 12, 25, 23, 0),
        )


def test_event_cannot_be_processed_before_it_occurs() -> None:
    event = make_event()

    with pytest.raises(InvalidValueObject, match="cannot be processed before"):
        event.mark_processed(at=NOW - timedelta(seconds=1))
