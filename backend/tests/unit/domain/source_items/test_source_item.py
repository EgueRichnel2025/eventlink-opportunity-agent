"""Tests for source-scoped publication identity and versioning."""

from datetime import UTC, datetime

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.shared.value_objects.language_code import LanguageCode
from opportunity_agent.domain.source_items.entities.source_item import (
    CompletenessAssessment,
    SourceItem,
)
from opportunity_agent.domain.source_items.entities.source_item_observation import (
    SourceItemObservation,
)
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
FINGERPRINT_A = "a" * 64
FINGERPRINT_B = "b" * 64


def make_source_pair():
    source_id = new_entity_id()
    identity = SourceIdentity(
        source_id=source_id,
        external_item_id=" post-001 ",
        canonical_url="HTTPS://EXAMPLE.COM:443/opportunities/1#details",
    )
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id=" rss-connector ",
        original_url="https://example.com/opportunities/1",
        retrieved_at=NOW,
        job_id=new_entity_id(),
    )
    return identity, provenance


def make_source_item(*, fingerprint: str | None = FINGERPRINT_A) -> SourceItem:
    identity, provenance = make_source_pair()
    return SourceItem.create(
        identity=identity,
        provenance=provenance,
        content_fingerprint=fingerprint,
        title="  Opportunity title  ",
        normalized_text="  Application is open.  ",
        content_type=" Text/HTML ",
        language=LanguageCode("EN-bj"),
    )


def revise(item: SourceItem, fingerprint: str) -> SourceItem:
    return item.revise(
        identity=item.identity,
        provenance=SourceProvenance(
            source_id=item.identity.source_id,
            connector_id="rss-connector",
            original_url="https://example.com/opportunities/1",
            retrieved_at=datetime(2026, 12, 15, 12, 0, tzinfo=UTC),
        ),
        content_fingerprint=fingerprint,
        title="Updated opportunity title",
        snippet=None,
        normalized_text="Applications now close in January.",
        author_label="Organizer",
        raw_content_ref=None,
        content_type="text/html",
        language=LanguageCode("en"),
        published_at=None,
        source_updated_at=None,
        completeness=CompletenessAssessment(missing_fields=frozenset({"funding"})),
    )


def test_source_identity_is_scoped_to_source_and_preserves_external_ids() -> None:
    identity, _ = make_source_pair()
    other_source = SourceIdentity(source_id=new_entity_id(), external_item_id="post-001")
    same_item = SourceIdentity(source_id=identity.source_id, external_item_id="post-001")

    assert identity.external_item_id == "post-001"
    assert identity.identifies_same_publication(same_item)
    assert not identity.identifies_same_publication(other_source)


def test_source_identity_normalizes_host_and_default_port_without_dropping_query() -> None:
    identity = SourceIdentity(
        source_id=new_entity_id(),
        canonical_url="HTTPS://Example.COM:443/path?edition=2027#section",
    )

    assert identity.canonical_url == "https://example.com/path?edition=2027#section"


def test_source_identity_requires_source_scoped_identifier() -> None:
    with pytest.raises(InvalidValueObject):
        SourceIdentity(source_id=new_entity_id())
    with pytest.raises(InvalidValueObject):
        SourceIdentity(source_id=new_entity_id(), canonical_url="javascript:alert(1)")
    with pytest.raises(InvalidValueObject):
        SourceIdentity(source_id=new_entity_id(), canonical_url="https://user:pass@example.com")


def test_source_provenance_requires_safe_url_and_aware_retrieval_time() -> None:
    source_id = new_entity_id()
    with pytest.raises(InvalidValueObject):
        SourceProvenance(source_id, "connector", "file:///etc/passwd", NOW)
    with pytest.raises(InvalidValueObject):
        SourceProvenance(source_id, "connector", "https://example.com", datetime(2026, 12, 14))


def test_source_item_normalizes_metadata_and_preserves_provenance() -> None:
    item = make_source_item()

    assert item.version == 1
    assert item.title == "Opportunity title"
    assert item.normalized_text == "Application is open."
    assert item.content_type == "text/html"
    assert str(item.language) == "en-BJ"
    assert item.identity.source_id == item.provenance.source_id


def test_source_item_rejects_source_mismatch_and_invalid_fingerprint() -> None:
    identity, provenance = make_source_pair()
    with pytest.raises(InvariantViolation):
        SourceItem.create(
            identity=identity,
            provenance=SourceProvenance(new_entity_id(), "connector", "https://example.com", NOW),
            content_fingerprint=FINGERPRINT_A,
        )
    with pytest.raises(InvalidValueObject):
        SourceItem.create(
            identity=identity,
            provenance=provenance,
            content_fingerprint="not-a-sha256",
        )


def test_same_fingerprint_does_not_create_a_new_source_item_version() -> None:
    item = make_source_item()

    assert revise(item, FINGERPRINT_A.upper()) is item
    assert item.version == 1


def test_changed_content_creates_new_version_with_stable_identity() -> None:
    original = make_source_item()
    revised = revise(original, FINGERPRINT_B)

    assert revised.version == 2
    assert revised.title == "Updated opportunity title"
    assert revised.source_item_id == original.source_item_id
    assert revised.identity == original.identity


def test_source_item_revision_rejects_different_publication_or_missing_fingerprint() -> None:
    item = make_source_item()
    other_identity = SourceIdentity(source_id=new_entity_id(), external_item_id="different")

    with pytest.raises(InvariantViolation):
        item.revise(
            identity=other_identity,
            provenance=SourceProvenance(
                source_id=other_identity.source_id,
                connector_id="connector",
                original_url="https://example.com/different",
                retrieved_at=NOW,
            ),
            content_fingerprint=FINGERPRINT_B,
            title=None,
            snippet=None,
            normalized_text=None,
            author_label=None,
            raw_content_ref=None,
            content_type=None,
            language=None,
            published_at=None,
            source_updated_at=None,
            completeness=CompletenessAssessment(),
        )
    with pytest.raises(InvariantViolation):
        revise(make_source_item(fingerprint=None), FINGERPRINT_B)


def test_identical_content_still_rejects_provenance_from_another_source() -> None:
    item = make_source_item()
    wrong_source = new_entity_id()

    with pytest.raises(InvariantViolation, match="original source"):
        item.revise(
            identity=item.identity,
            provenance=SourceProvenance(
                source_id=wrong_source,
                connector_id="connector",
                original_url="https://other.example/item",
                retrieved_at=NOW,
            ),
            content_fingerprint=FINGERPRINT_A,
            title=item.title,
            snippet=item.snippet,
            normalized_text=item.normalized_text,
            author_label=item.author_label,
            raw_content_ref=item.raw_content_ref,
            content_type=item.content_type,
            language=item.language,
            published_at=item.published_at,
            source_updated_at=item.source_updated_at,
            completeness=item.completeness,
        )


def test_unchanged_fingerprint_still_requires_matching_provenance() -> None:
    item = make_source_item()
    wrong_source = SourceProvenance(
        source_id=new_entity_id(),
        connector_id="rss-connector",
        original_url="https://example.com/opportunities/1",
        retrieved_at=NOW,
    )

    with pytest.raises(InvariantViolation, match="original source"):
        item.revise(
            identity=item.identity,
            provenance=wrong_source,
            content_fingerprint=FINGERPRINT_A,
            title=item.title,
            snippet=item.snippet,
            normalized_text=item.normalized_text,
            author_label=item.author_label,
            raw_content_ref=item.raw_content_ref,
            content_type=item.content_type,
            language=item.language,
            published_at=item.published_at,
            source_updated_at=item.source_updated_at,
            completeness=item.completeness,
        )


def test_source_item_rejects_boolean_version_and_invalid_content_type() -> None:
    identity, provenance = make_source_pair()
    with pytest.raises(InvalidValueObject):
        SourceItem(
            source_item_id=new_entity_id(),
            identity=identity,
            provenance=provenance,
            content_fingerprint=FINGERPRINT_A,
            retrieved_at=NOW,
            version=True,  # type: ignore[arg-type]
        )
    with pytest.raises(InvalidValueObject):
        SourceItem.create(
            identity=identity,
            provenance=provenance,
            content_fingerprint=FINGERPRINT_A,
            content_type="*/*",
        )


def test_source_item_observation_records_exact_content_version_and_provenance() -> None:
    item = make_source_item()

    observation = SourceItemObservation.create(
        source_item=item,
        provenance=item.provenance,
    )

    assert observation.source_item_id == item.source_item_id
    assert observation.source_item_version == 1
    assert observation.provenance == item.provenance
    assert observation.observation_id is not None


@pytest.mark.parametrize("invalid_version", [0, -1, True, 1.0])
def test_source_item_observation_rejects_invalid_version(invalid_version) -> None:
    item = make_source_item()

    with pytest.raises(InvalidValueObject):
        SourceItemObservation(
            observation_id=new_entity_id(),
            source_item_id=item.source_item_id,
            source_item_version=invalid_version,
            provenance=item.provenance,
        )


def test_source_item_observation_rejects_provenance_from_another_source() -> None:
    item = make_source_item()
    other_source_provenance = SourceProvenance(
        source_id=new_entity_id(),
        connector_id="different-source-connector",
        original_url="https://other.example/opportunity",
        retrieved_at=NOW,
    )

    with pytest.raises(InvariantViolation, match="same source"):
        SourceItemObservation.create(
            source_item=item,
            provenance=other_source_provenance,
        )
