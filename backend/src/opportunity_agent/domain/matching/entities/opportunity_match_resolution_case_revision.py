"""Immutable audit snapshot for one identity-resolution case lifecycle revision."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.matching.value_objects.match_resolution_case_event_type import (
    MatchResolutionCaseEventType,
)
from opportunity_agent.domain.matching.value_objects.match_resolution_case_status import (
    MatchResolutionCaseStatus,
    MatchResolutionResumeCondition,
    MatchResolutionTriggerReason,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class OpportunityMatchResolutionCaseRevision:
    """Point-in-time case lifecycle state linked to the evaluation that produced it."""

    revision_id: EntityId
    case_id: EntityId
    revision: int
    event_type: MatchResolutionCaseEventType
    evaluation_id: EntityId
    status: MatchResolutionCaseStatus
    trigger_reason: MatchResolutionTriggerReason
    resume_condition: MatchResolutionResumeCondition | None
    closure_rationale: str | None
    occurred_at: datetime

    def __post_init__(self) -> None:
        if type(self.revision) is not int or self.revision < 1:
            raise InvalidValueObject("Resolution case audit revision must be a positive integer.")
        if self.occurred_at.tzinfo is None or self.occurred_at.utcoffset() is None:
            raise InvalidValueObject("Resolution case audit timestamp must be timezone-aware.")
        if type(self.event_type) is not MatchResolutionCaseEventType:
            raise InvalidValueObject("Resolution case audit event type must be declared.")
        if type(self.status) is not MatchResolutionCaseStatus:
            raise InvalidValueObject("Resolution case audit status must be declared.")
        if type(self.trigger_reason) is not MatchResolutionTriggerReason:
            raise InvalidValueObject("Resolution case audit trigger reason must be declared.")

        closed = self.status in {
            MatchResolutionCaseStatus.RESOLVED,
            MatchResolutionCaseStatus.SUPERSEDED,
        }
        if closed:
            if self.resume_condition is not None:
                raise InvalidValueObject("A closed audit revision cannot have a resume condition.")
            if self.closure_rationale is None or not self.closure_rationale.strip():
                raise InvalidValueObject("A closed audit revision requires a closure rationale.")
        else:
            if self.closure_rationale is not None:
                raise InvalidValueObject("An open audit revision cannot have closure rationale.")
            if self.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE:
                if (
                    self.resume_condition
                    is not MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED
                ):
                    raise InvalidValueObject(
                        "A waiting audit revision requires its resume condition."
                    )
            elif self.resume_condition is not None:
                raise InvalidValueObject("A ready audit revision cannot have a resume condition.")

        waiting = MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
        ready = MatchResolutionCaseStatus.READY_FOR_REEVALUATION
        expected_status = {
            MatchResolutionCaseEventType.OPENED: waiting,
            MatchResolutionCaseEventType.EVIDENCE_REFRESHED: waiting,
            MatchResolutionCaseEventType.REOPENED: waiting,
            MatchResolutionCaseEventType.EVIDENCE_CHANGED: ready,
            MatchResolutionCaseEventType.REEVALUATION_DEFERRED: ready,
            MatchResolutionCaseEventType.RESOLVED: MatchResolutionCaseStatus.RESOLVED,
            MatchResolutionCaseEventType.SUPERSEDED: MatchResolutionCaseStatus.SUPERSEDED,
        }
        if self.status is not expected_status[self.event_type]:
            raise InvalidValueObject(
                "Resolution case audit event does not match its lifecycle status."
            )


__all__ = ["OpportunityMatchResolutionCaseRevision"]
