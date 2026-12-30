"""Tests for the immutable validation-profile approval lifecycle."""

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)
from opportunity_agent.domain.validation.entities.opportunity_validation_rule_set import (
    OpportunityValidationRuleSet,
)
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)

_NOW = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)


def _rule_set(version: str = "rules-v1") -> OpportunityValidationRuleSet:
    return OpportunityValidationRuleSet(
        category="scholarship",
        version=version,
        required_fields=("opportunity.title", "application.url"),
        critical_fields=("opportunity.title",),
    )


def _draft(**overrides: object) -> OpportunityValidationProfileRevision:
    values: dict[str, object] = {
        "rule_set": _rule_set(),
        "context_key": "general",
        "at": _NOW,
        "actor_reference": "project-owner",
        "reason": "Initial profile proposal.",
    }
    values.update(overrides)
    return OpportunityValidationProfileRevision.create_draft(**values)  # type: ignore[arg-type]


def test_create_draft_is_not_approved_and_starts_revision_one() -> None:
    draft = _draft()

    assert draft.revision == 1
    assert draft.status is OpportunityValidationProfileStatus.DRAFT
    assert draft.reviewed_at is None
    assert draft.rule_set.category == "scholarship"
    assert draft.context_key == "general"


def test_submit_for_review_appends_revision_without_approval() -> None:
    draft = _draft()

    submitted = draft.submit_for_review(
        at=_NOW + timedelta(minutes=1),
        actor_reference="project-owner",
        reason="Ready for validation-policy review.",
    )

    assert submitted.profile_id == draft.profile_id
    assert submitted.revision == 2
    assert submitted.status is OpportunityValidationProfileStatus.IN_REVIEW
    assert submitted.reviewed_at is None
    assert draft.status is OpportunityValidationProfileStatus.DRAFT


def test_approval_requires_review_submission_and_records_review_time() -> None:
    draft = _draft()
    with pytest.raises(InvariantViolation, match="expected IN_REVIEW"):
        draft.approve(
            at=_NOW + timedelta(minutes=2),
            actor_reference="project-owner",
            reason="Not submitted.",
        )

    submitted = draft.submit_for_review(
        at=_NOW + timedelta(minutes=1),
        actor_reference="project-owner",
        reason="Submit for review.",
    )
    approved_at = _NOW + timedelta(minutes=2)
    approved = submitted.approve(
        at=approved_at,
        actor_reference="project-owner",
        reason="Profile reviewed and approved.",
    )

    assert approved.profile_id == draft.profile_id
    assert approved.revision == 3
    assert approved.status is OpportunityValidationProfileStatus.APPROVED
    assert approved.reviewed_at == approved_at
    assert submitted.status is OpportunityValidationProfileStatus.IN_REVIEW


def test_retirement_preserves_original_approval_timestamp() -> None:
    submitted = _draft().submit_for_review(
        at=_NOW + timedelta(minutes=1),
        actor_reference="project-owner",
        reason="Submit for review.",
    )
    approved_at = _NOW + timedelta(minutes=2)
    approved = submitted.approve(
        at=approved_at,
        actor_reference="project-owner",
        reason="Approved.",
    )

    retired = approved.retire(
        at=_NOW + timedelta(minutes=3),
        actor_reference="project-owner",
        reason="Replaced by a newer profile.",
    )

    assert retired.revision == 4
    assert retired.status is OpportunityValidationProfileStatus.RETIRED
    assert retired.reviewed_at == approved_at
    assert approved.status is OpportunityValidationProfileStatus.APPROVED


def test_retirement_is_not_allowed_before_approval() -> None:
    with pytest.raises(InvariantViolation, match="expected APPROVED"):
        _draft().retire(
            at=_NOW + timedelta(minutes=1),
            actor_reference="project-owner",
            reason="Cannot retire draft.",
        )


def test_retired_profile_cannot_be_reactivated() -> None:
    submitted = _draft().submit_for_review(
        at=_NOW + timedelta(minutes=1),
        actor_reference="project-owner",
        reason="Submit.",
    )
    approved = submitted.approve(
        at=_NOW + timedelta(minutes=2),
        actor_reference="project-owner",
        reason="Approve.",
    )
    retired = approved.retire(
        at=_NOW + timedelta(minutes=3),
        actor_reference="project-owner",
        reason="Retire.",
    )

    with pytest.raises(InvariantViolation, match="expected DRAFT"):
        retired.submit_for_review(
            at=_NOW + timedelta(minutes=4),
            actor_reference="project-owner",
            reason="Attempt to resubmit.",
        )


def test_revision_rejects_out_of_order_timestamp() -> None:
    draft = _draft()

    with pytest.raises(InvariantViolation, match="before its previous revision"):
        draft.submit_for_review(
            at=_NOW - timedelta(seconds=1),
            actor_reference="project-owner",
            reason="Out of order.",
        )


@pytest.mark.parametrize("field,value", [("context_key", ""), ("context_key", "../admin")])
def test_profile_rejects_invalid_context_key(field: str, value: str) -> None:
    with pytest.raises(InvalidValueObject, match="context key"):
        _draft(**{field: value})


def test_profile_revision_rejects_naive_approval_timestamp() -> None:
    draft = _draft()
    submitted = draft.submit_for_review(
        at=_NOW + timedelta(minutes=1),
        actor_reference="project-owner",
        reason="Submit.",
    )

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        submitted.approve(
            at=datetime(2026, 12, 27, 12, 2),
            actor_reference="project-owner",
            reason="Naive timestamp.",
        )


def test_approved_and_retired_states_cannot_be_constructed_without_review() -> None:
    draft = _draft()

    for state in (
        OpportunityValidationProfileStatus.APPROVED,
        OpportunityValidationProfileStatus.RETIRED,
    ):
        with pytest.raises(InvariantViolation, match="approval timestamp"):
            replace(draft, status=state)


def test_revision_is_immutable() -> None:
    draft = _draft()

    with pytest.raises(FrozenInstanceError):
        draft.revision = 2  # type: ignore[misc]


def test_profile_revision_requires_uuid_identity() -> None:
    with pytest.raises(InvalidValueObject, match="ID must be a UUID"):
        replace(_draft(), profile_id="not-a-uuid")


def test_review_timestamp_cannot_follow_revision_timestamp() -> None:
    draft = _draft()
    with pytest.raises(InvariantViolation, match="cannot follow the revision"):
        replace(
            draft,
            status=OpportunityValidationProfileStatus.APPROVED,
            reviewed_at=_NOW + timedelta(seconds=1),
        )


def test_profile_identity_is_a_uuid() -> None:
    assert type(_draft().profile_id) is type(uuid4())
