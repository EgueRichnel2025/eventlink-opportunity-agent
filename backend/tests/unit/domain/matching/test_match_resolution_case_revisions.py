"""Tests for immutable lifecycle audit snapshots."""

from datetime import UTC, datetime

import pytest

from opportunity_agent.domain.matching import (
    MatchResolutionCaseEventType,
    MatchResolutionCaseStatus,
    MatchResolutionResumeCondition,
    MatchResolutionTriggerReason,
    OpportunityMatchResolutionCaseRevision,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id

NOW = datetime(2026, 12, 27, 1, 0, tzinfo=UTC)


def revision(
    *,
    event: MatchResolutionCaseEventType,
    status: MatchResolutionCaseStatus,
    resume: MatchResolutionResumeCondition | None = None,
    closure: str | None = None,
    number: int = 1,
    at: datetime = NOW,
) -> OpportunityMatchResolutionCaseRevision:
    return OpportunityMatchResolutionCaseRevision(
        revision_id=new_entity_id(),
        case_id=new_entity_id(),
        revision=number,
        event_type=event,
        evaluation_id=new_entity_id(),
        status=status,
        trigger_reason=MatchResolutionTriggerReason.IDENTITY_EVIDENCE_MISSING,
        resume_condition=resume,
        closure_rationale=closure,
        occurred_at=at,
    )


def test_opened_revision_preserves_waiting_state_and_resume_condition() -> None:
    item = revision(
        event=MatchResolutionCaseEventType.OPENED,
        status=MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
        resume=MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED,
    )

    assert item.revision == 1
    assert item.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
    assert item.resume_condition is MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED


def test_evidence_changed_revision_preserves_ready_state_without_resume_condition() -> None:
    item = revision(
        event=MatchResolutionCaseEventType.EVIDENCE_CHANGED,
        status=MatchResolutionCaseStatus.READY_FOR_REEVALUATION,
        number=2,
    )

    assert item.event_type is MatchResolutionCaseEventType.EVIDENCE_CHANGED
    assert item.status is MatchResolutionCaseStatus.READY_FOR_REEVALUATION
    assert item.resume_condition is None


def test_closed_revision_requires_closure_rationale() -> None:
    item = revision(
        event=MatchResolutionCaseEventType.RESOLVED,
        status=MatchResolutionCaseStatus.RESOLVED,
        closure="Official evidence established distinct opportunities.",
        number=4,
    )

    assert item.closure_rationale == "Official evidence established distinct opportunities."


def test_revision_rejects_event_status_mismatch() -> None:
    with pytest.raises(InvalidValueObject, match="event does not match"):
        revision(
            event=MatchResolutionCaseEventType.EVIDENCE_CHANGED,
            status=MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
            resume=MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED,
        )


def test_revision_rejects_naive_timestamp_and_blank_closure() -> None:
    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        revision(
            event=MatchResolutionCaseEventType.OPENED,
            status=MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
            resume=MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED,
            at=datetime(2026, 12, 27, 1, 0),
        )
    with pytest.raises(InvalidValueObject, match="closure rationale"):
        revision(
            event=MatchResolutionCaseEventType.RESOLVED,
            status=MatchResolutionCaseStatus.RESOLVED,
            closure="  ",
        )
