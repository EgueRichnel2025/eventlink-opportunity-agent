"""Tests for immutable domain opportunity events."""

from datetime import UTC, datetime

import pytest

from opportunity_agent.domain.opportunities.events.opportunity_events import (
    OpportunityCreated,
    OpportunityStatusChanged,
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


def test_creation_event_requires_initial_version_and_aware_timestamp() -> None:
    event = OpportunityCreated(
        opportunity_id=new_entity_id(),
        initial_version=OpportunityVersion(1),
        occurred_at=NOW,
    )
    assert event.initial_version == OpportunityVersion(1)

    with pytest.raises(InvariantViolation):
        OpportunityCreated(
            opportunity_id=new_entity_id(),
            initial_version=OpportunityVersion(2),
            occurred_at=NOW,
        )
    with pytest.raises(InvalidValueObject):
        OpportunityCreated(
            opportunity_id=new_entity_id(),
            initial_version=OpportunityVersion(1),
            occurred_at=datetime(2026, 12, 14, 12, 0),
        )


def test_status_event_requires_a_real_transition_and_later_version() -> None:
    event = OpportunityStatusChanged(
        opportunity_id=new_entity_id(),
        previous_status=OpportunityStatus.CANDIDATE,
        new_status=OpportunityStatus.REVIEW_REQUIRED,
        version=OpportunityVersion(2),
        occurred_at=NOW,
    )
    assert event.previous_status is OpportunityStatus.CANDIDATE

    with pytest.raises(InvariantViolation):
        OpportunityStatusChanged(
            opportunity_id=new_entity_id(),
            previous_status=OpportunityStatus.CANDIDATE,
            new_status=OpportunityStatus.CANDIDATE,
            version=OpportunityVersion(2),
            occurred_at=NOW,
        )
    with pytest.raises(InvariantViolation):
        OpportunityStatusChanged(
            opportunity_id=new_entity_id(),
            previous_status=OpportunityStatus.CANDIDATE,
            new_status=OpportunityStatus.REVIEW_REQUIRED,
            version=OpportunityVersion(1),
            occurred_at=NOW,
        )


def test_status_event_normalizes_optional_evidence_reference() -> None:
    event = OpportunityStatusChanged(
        opportunity_id=new_entity_id(),
        previous_status=OpportunityStatus.PUBLISHABLE,
        new_status=OpportunityStatus.ACTIVE,
        version=OpportunityVersion(2),
        occurred_at=NOW,
        evidence_reference=" eventlink-confirmation-1 ",
    )
    assert event.evidence_reference == "eventlink-confirmation-1"
