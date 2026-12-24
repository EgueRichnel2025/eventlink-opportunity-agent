"""Tests for canonical opportunity lifecycle and version invariants."""

from datetime import UTC, date, datetime, timedelta

import pytest

from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.policies.opportunity_lifecycle_policy import (
    OpportunityLifecyclePolicy,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_classification import (
    ClassificationEvidence,
    OpportunityClassification,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_status import (
    OpportunityStatus,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def make_opportunity() -> CanonicalOpportunity:
    return CanonicalOpportunity.create(
        title="  Opportunity title ",
        category=" scholarship ",
        organizer=" Organizer ",
        description=" Description ",
        source_item_ids=frozenset({new_entity_id()}),
        at=NOW,
    )


def make_classification(
    *, opportunity_type: str = "SCHOLARSHIP", evidence_field: str = "funding.instruments"
) -> OpportunityClassification:
    return OpportunityClassification(
        classifier_version="1.0.0",
        opportunity_type=opportunity_type,
        target_audience="STUDENTS",
        audience_segments=("undergraduate", "graduate"),
        student_relevance="HIGH",
        student_relevance_score=90,
        international_individual_eligibility="ELIGIBLE",
        international_organization_eligibility="UNKNOWN",
        foreign_components_allowed=None,
        funding_coverage="FULL",
        confidence="HIGH",
        evidence=(ClassificationEvidence(evidence_field, "Explicit source metadata."),),
    )


def test_creation_starts_as_candidate_with_source_evidence() -> None:
    opportunity = make_opportunity()

    assert opportunity.status is OpportunityStatus.CANDIDATE
    assert opportunity.version == OpportunityVersion(1)
    assert opportunity.title == "Opportunity title"
    assert opportunity.category == "scholarship"
    assert opportunity.organizer == "Organizer"
    assert len(opportunity.source_item_ids) == 1


def test_opportunity_requires_a_source_item_and_valid_dates() -> None:
    with pytest.raises(InvariantViolation):
        CanonicalOpportunity.create(
            title="Title", category="category", source_item_ids=frozenset(), at=NOW
        )
    with pytest.raises(InvalidValueObject):
        CanonicalOpportunity.create(
            title="Title",
            category="category",
            source_item_ids=frozenset({new_entity_id()}),
            at=datetime(2026, 12, 14),
        )


def test_details_revision_increments_version_only_when_changed() -> None:
    opportunity = make_opportunity()
    unchanged = opportunity.revise_details(
        title=opportunity.title,
        category=opportunity.category,
        organizer=opportunity.organizer,
        description=opportunity.description,
        at=NOW + timedelta(days=1),
    )
    revised = opportunity.revise_details(
        title="Updated title",
        category=opportunity.category,
        organizer=opportunity.organizer,
        description=opportunity.description,
        at=NOW + timedelta(days=1),
    )

    assert unchanged is opportunity
    assert revised.version == OpportunityVersion(2)
    assert revised.opportunity_id == opportunity.opportunity_id
    assert revised.updated_at > opportunity.updated_at


def test_older_revision_cannot_regress_the_canonical_record() -> None:
    opportunity = make_opportunity().revise_details(
        title="Newer title",
        category="scholarship",
        organizer="Organizer",
        description="Description",
        at=NOW + timedelta(days=1),
    )

    with pytest.raises(InvariantViolation, match="older update"):
        opportunity.revise_details(
            title="Stale title",
            category="scholarship",
            organizer="Organizer",
            description="Description",
            at=NOW,
        )


def test_attaching_source_item_is_idempotent_and_versions_real_changes() -> None:
    opportunity = make_opportunity()
    existing = next(iter(opportunity.source_item_ids))
    new_item = new_entity_id()

    assert opportunity.attach_source_item(existing, at=NOW) is opportunity
    updated = opportunity.attach_source_item(new_item, at=NOW + timedelta(minutes=1))

    assert updated.source_item_ids == opportunity.source_item_ids | {new_item}
    assert updated.version == OpportunityVersion(2)


def test_candidate_and_review_required_transitions_follow_the_approved_matrix() -> None:
    opportunity = make_opportunity()
    review = opportunity.transition_to(
        OpportunityStatus.REVIEW_REQUIRED, at=NOW + timedelta(minutes=1)
    )
    candidate = review.transition_to(OpportunityStatus.CANDIDATE, at=NOW + timedelta(minutes=2))
    publishable = candidate.transition_to(
        OpportunityStatus.PUBLISHABLE, at=NOW + timedelta(minutes=3)
    )

    assert review.status is OpportunityStatus.REVIEW_REQUIRED
    assert candidate.status is OpportunityStatus.CANDIDATE
    assert publishable.status is OpportunityStatus.PUBLISHABLE
    assert publishable.version == OpportunityVersion(4)


def test_activation_requires_a_delivery_confirmation_reference() -> None:
    publishable = make_opportunity().transition_to(
        OpportunityStatus.PUBLISHABLE, at=NOW + timedelta(minutes=1)
    )

    with pytest.raises(InvariantViolation, match="requires an evidence reference"):
        publishable.transition_to(OpportunityStatus.ACTIVE, at=NOW + timedelta(minutes=2))

    active = publishable.transition_to(
        OpportunityStatus.ACTIVE,
        at=NOW + timedelta(minutes=2),
        evidence_reference="eventlink-confirmation-123",
    )
    assert active.status is OpportunityStatus.ACTIVE
    assert active.status_evidence_reference == "eventlink-confirmation-123"


def test_expiration_and_cancellation_require_evidence() -> None:
    active = (
        make_opportunity()
        .transition_to(OpportunityStatus.PUBLISHABLE, at=NOW + timedelta(minutes=1))
        .transition_to(
            OpportunityStatus.ACTIVE,
            at=NOW + timedelta(minutes=2),
            evidence_reference="eventlink-confirmation-123",
        )
    )

    with pytest.raises(InvariantViolation):
        active.transition_to(OpportunityStatus.CANCELLED, at=NOW + timedelta(minutes=3))
    expired = active.transition_to(
        OpportunityStatus.EXPIRED,
        at=NOW + timedelta(minutes=3),
        evidence_reference="verified-deadline-source-item",
    )
    assert expired.status is OpportunityStatus.EXPIRED
    assert expired.status_evidence_reference == "verified-deadline-source-item"


def test_rejected_and_terminal_states_cannot_be_reactivated() -> None:
    rejected = make_opportunity().transition_to(
        OpportunityStatus.REJECTED, at=NOW + timedelta(minutes=1)
    )

    with pytest.raises(InvariantViolation):
        rejected.transition_to(OpportunityStatus.CANDIDATE, at=NOW + timedelta(minutes=2))
    archived = rejected.transition_to(OpportunityStatus.ARCHIVED, at=NOW + timedelta(minutes=2))
    with pytest.raises(InvariantViolation):
        archived.transition_to(OpportunityStatus.CANDIDATE, at=NOW + timedelta(minutes=3))


def test_lifecycle_policy_matches_canonical_transition_matrix() -> None:
    assert OpportunityLifecyclePolicy.can_transition(
        OpportunityStatus.PUBLISHABLE, OpportunityStatus.ACTIVE
    )
    assert not OpportunityLifecyclePolicy.can_transition(
        OpportunityStatus.CANDIDATE, OpportunityStatus.ACTIVE
    )


def test_lifecycle_transition_rejects_out_of_order_timestamp() -> None:
    opportunity = make_opportunity().revise_details(
        title="Changed",
        category="scholarship",
        organizer="Organizer",
        description="Description",
        at=NOW + timedelta(minutes=2),
    )

    with pytest.raises(InvariantViolation, match="older lifecycle event"):
        opportunity.transition_to(OpportunityStatus.REVIEW_REQUIRED, at=NOW + timedelta(minutes=1))


def test_source_item_collection_is_immutable_after_construction() -> None:
    source_ids = {new_entity_id()}
    opportunity = CanonicalOpportunity.create(
        title="Title", category="category", source_item_ids=source_ids, at=NOW
    )

    source_ids.add(new_entity_id())

    assert isinstance(opportunity.source_item_ids, frozenset)
    assert len(opportunity.source_item_ids) == 1


def test_transition_rejects_blank_evidence_reference() -> None:
    publishable = make_opportunity().transition_to(
        OpportunityStatus.PUBLISHABLE, at=NOW + timedelta(minutes=1)
    )

    with pytest.raises(InvariantViolation, match="requires an evidence reference"):
        publishable.transition_to(
            OpportunityStatus.ACTIVE,
            at=NOW + timedelta(minutes=2),
            evidence_reference="   ",
        )


def test_opportunity_rejects_untyped_version_value() -> None:
    with pytest.raises(InvalidValueObject):
        CanonicalOpportunity(
            opportunity_id=new_entity_id(),
            title="Title",
            category="category",
            source_item_ids=frozenset({new_entity_id()}),
            created_at=NOW,
            updated_at=NOW,
            version=1,  # type: ignore[arg-type]
        )
    with pytest.raises(InvalidValueObject):
        OpportunityVersion(True)  # type: ignore[arg-type]
    with pytest.raises(InvalidValueObject):
        OpportunityVersion(1.5)  # type: ignore[arg-type]


def test_activation_rejects_blank_confirmation_reference() -> None:
    publishable = make_opportunity().transition_to(
        OpportunityStatus.PUBLISHABLE, at=NOW + timedelta(minutes=1)
    )

    with pytest.raises(InvariantViolation, match="requires an evidence reference"):
        publishable.transition_to(
            OpportunityStatus.ACTIVE,
            at=NOW + timedelta(minutes=2),
            evidence_reference="   ",
        )


def test_classification_is_preserved_and_versions_only_when_changed() -> None:
    classification = make_classification()
    opportunity = CanonicalOpportunity.create(
        title="Opportunity",
        category="SCHOLARSHIP",
        source_item_ids=frozenset({new_entity_id()}),
        at=NOW,
        classification=classification,
    )

    unchanged = opportunity.revise_details(
        title=opportunity.title,
        category=opportunity.category,
        organizer=opportunity.organizer,
        description=opportunity.description,
        at=NOW + timedelta(minutes=1),
    )
    revised = opportunity.revise_details(
        title=opportunity.title,
        category=opportunity.category,
        organizer=opportunity.organizer,
        description=opportunity.description,
        at=NOW + timedelta(minutes=2),
        classification=make_classification(opportunity_type="FELLOWSHIP"),
    )

    assert unchanged is opportunity
    assert revised.version == OpportunityVersion(2)
    assert revised.classification == make_classification(opportunity_type="FELLOWSHIP")
    assert opportunity.classification == classification


def test_details_revision_keeps_existing_classification_when_omitted() -> None:
    classification = make_classification()
    opportunity = CanonicalOpportunity.create(
        title="Opportunity",
        category="SCHOLARSHIP",
        source_item_ids=frozenset({new_entity_id()}),
        at=NOW,
        classification=classification,
    )

    revised = opportunity.revise_details(
        title="Updated opportunity",
        category=opportunity.category,
        organizer=None,
        description=None,
        at=NOW + timedelta(minutes=1),
    )

    assert revised.version == OpportunityVersion(2)
    assert revised.classification is classification


def test_refreshing_linked_source_revision_advances_version_without_changing_details() -> None:
    opportunity = make_opportunity()
    source_item_id = next(iter(opportunity.source_item_ids))

    refreshed = opportunity.refresh_source_item_revision(
        source_item_id,
        at=NOW + timedelta(minutes=1),
    )

    assert refreshed.version == OpportunityVersion(2)
    assert refreshed.source_item_ids == opportunity.source_item_ids
    assert refreshed.title == opportunity.title
    assert refreshed.classification == opportunity.classification
    assert refreshed.updated_at == NOW + timedelta(minutes=1)


def test_refreshing_unlinked_source_revision_is_rejected() -> None:
    opportunity = make_opportunity()

    with pytest.raises(InvariantViolation, match="already-linked"):
        opportunity.refresh_source_item_revision(new_entity_id(), at=NOW + timedelta(minutes=1))


def test_classification_evidence_requires_complete_versioned_provenance() -> None:
    with pytest.raises(InvariantViolation, match="Source provenance"):
        ClassificationEvidence(
            field="title",
            explanation="Explicit title evidence.",
            source_item_id=new_entity_id(),
            source_item_version=1,
        )


def test_application_details_are_normalized_and_preserved_by_revisions() -> None:
    opportunity = CanonicalOpportunity.create(
        title="Fellowship",
        category="FELLOWSHIP",
        source_item_ids=frozenset({new_entity_id()}),
        at=NOW,
        application_deadline=date(2027, 1, 31),
        application_url="HTTPS://Apply.Example.org/fellowship",
    )

    assert opportunity.application_deadline == date(2027, 1, 31)
    assert opportunity.application_url == "https://apply.example.org/fellowship"

    revised = opportunity.revise_details(
        title=opportunity.title,
        category=opportunity.category,
        organizer=opportunity.organizer,
        description=opportunity.description,
        at=NOW + timedelta(days=1),
    )
    assert revised is opportunity

    deadline_revision = opportunity.revise_details(
        title=opportunity.title,
        category=opportunity.category,
        organizer=opportunity.organizer,
        description=opportunity.description,
        application_deadline=date(2027, 2, 15),
        application_url="https://apply.example.org/updated",
        at=NOW + timedelta(days=1),
    )
    assert deadline_revision.application_deadline == date(2027, 2, 15)
    assert deadline_revision.application_url == "https://apply.example.org/updated"


def test_application_url_must_be_absolute_http_or_https() -> None:
    with pytest.raises(InvalidValueObject, match="HTTP or HTTPS"):
        CanonicalOpportunity.create(
            title="Fellowship",
            category="FELLOWSHIP",
            source_item_ids=frozenset({new_entity_id()}),
            at=NOW,
            application_url="javascript:alert(1)",
        )
