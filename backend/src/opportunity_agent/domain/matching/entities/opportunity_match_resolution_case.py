"""Durable lifecycle aggregate for autonomous resolution of an uncertain identity pair."""

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import datetime

from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)
from opportunity_agent.domain.matching.value_objects.match_resolution_case_status import (
    MatchResolutionCaseStatus,
    MatchResolutionResumeCondition,
    MatchResolutionTriggerReason,
)
from opportunity_agent.domain.matching.value_objects.opportunity_match_evaluation_status import (
    OpportunityMatchEvaluationStatus,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id

_UNRESOLVED_STATUSES = frozenset(
    {
        OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT,
        OpportunityMatchEvaluationStatus.UNCERTAIN,
        OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE,
    }
)


def _trigger_for(
    status: OpportunityMatchEvaluationStatus,
) -> MatchResolutionTriggerReason:
    if status is OpportunityMatchEvaluationStatus.INTERNAL_CONFLICT:
        return MatchResolutionTriggerReason.INTERNAL_IDENTITY_CONFLICT
    if status is OpportunityMatchEvaluationStatus.INSUFFICIENT_EVIDENCE:
        return MatchResolutionTriggerReason.IDENTITY_EVIDENCE_MISSING
    if status is OpportunityMatchEvaluationStatus.UNCERTAIN:
        return MatchResolutionTriggerReason.IDENTITY_EVIDENCE_UNRESOLVED
    raise InvalidValueObject("Only unresolved identity evaluations can open a resolution case.")


def _require_aware(value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject("Resolution case timestamps must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class OpportunityMatchResolutionCase:
    """One source-version/canonical-version identity question and its current disposition.

    A waiting case is dormant until relevant evidence changes. It does not poll the
    same sources repeatedly, change an opportunity's publication state, or create
    a merge/separation decision.
    """

    case_id: EntityId
    current_evaluation: OpportunityMatchEvaluation
    trigger_reason: MatchResolutionTriggerReason
    status: MatchResolutionCaseStatus
    revision: int
    opened_at: datetime
    updated_at: datetime
    resume_condition: MatchResolutionResumeCondition | None
    closed_at: datetime | None = None
    closure_rationale: str | None = None

    def __post_init__(self) -> None:
        if type(self.current_evaluation) is not OpportunityMatchEvaluation:
            raise InvalidValueObject("Resolution case requires a durable match evaluation.")
        if type(self.trigger_reason) is not MatchResolutionTriggerReason:
            raise InvalidValueObject("Resolution case trigger reason must be declared.")
        if type(self.status) is not MatchResolutionCaseStatus:
            raise InvalidValueObject("Resolution case status must be declared.")
        if type(self.revision) is not int or self.revision < 1:
            raise InvalidValueObject("Resolution case revision must be a positive integer.")

        _require_aware(self.opened_at)
        _require_aware(self.updated_at)
        if self.updated_at < self.opened_at:
            raise InvalidValueObject("Resolution case update cannot precede its opening.")
        if self.closed_at is not None:
            _require_aware(self.closed_at)
            if self.closed_at < self.opened_at or self.closed_at < self.updated_at:
                raise InvalidValueObject("Resolution case closure time is inconsistent.")

        evaluation_status = self.current_evaluation.status
        if self.status in {
            MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
            MatchResolutionCaseStatus.READY_FOR_REEVALUATION,
        }:
            if self.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE and (
                evaluation_status not in _UNRESOLVED_STATUSES
            ):
                raise InvalidValueObject(
                    "A waiting resolution case must reference an unresolved evaluation."
                )
            if self.status is MatchResolutionCaseStatus.READY_FOR_REEVALUATION and (
                evaluation_status not in _UNRESOLVED_STATUSES
                and evaluation_status
                not in {
                    OpportunityMatchEvaluationStatus.DECISIVE_SAME,
                    OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT,
                }
            ):
                raise InvalidValueObject(
                    "A ready resolution case must reference a matchable prior evaluation."
                )
            if self.status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE and (
                self.resume_condition
                is not MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED
            ):
                raise InvalidValueObject(
                    "A waiting resolution case must wait for relevant evidence to change."
                )
            if self.status is MatchResolutionCaseStatus.READY_FOR_REEVALUATION and (
                self.resume_condition is not None
            ):
                raise InvalidValueObject(
                    "A ready resolution case cannot retain a waiting condition."
                )
            if self.closed_at is not None or self.closure_rationale is not None:
                raise InvalidValueObject("An open resolution case cannot have closure metadata.")
            if (
                evaluation_status in _UNRESOLVED_STATUSES
                and self.trigger_reason is not _trigger_for(evaluation_status)
            ):
                raise InvalidValueObject("Resolution case trigger does not match its evaluation.")
        elif self.status is MatchResolutionCaseStatus.RESOLVED:
            if evaluation_status not in {
                OpportunityMatchEvaluationStatus.DECISIVE_SAME,
                OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT,
            }:
                raise InvalidValueObject("A resolved case requires a decisive evaluation.")
            self._require_closure()
        elif self.status is MatchResolutionCaseStatus.SUPERSEDED:
            if evaluation_status is not OpportunityMatchEvaluationStatus.STALE_CANDIDATE:
                raise InvalidValueObject("A superseded case requires a stale-candidate evaluation.")
            self._require_closure()

    def _require_closure(self) -> None:
        if self.closed_at is None:
            raise InvalidValueObject("A closed resolution case requires a closure timestamp.")
        if self.resume_condition is not None:
            raise InvalidValueObject("A closed resolution case cannot have a resume condition.")
        if self.closure_rationale is None or not self.closure_rationale.strip():
            raise InvalidValueObject("A closed resolution case requires a closure rationale.")

    @classmethod
    def open(
        cls,
        evaluation: OpportunityMatchEvaluation,
        *,
        at: datetime,
    ) -> OpportunityMatchResolutionCase:
        """Open a case only for an explicit unresolved identity evaluation."""
        trigger = _trigger_for(evaluation.status)
        _require_aware(at)
        if at < evaluation.evaluated_at:
            raise InvalidValueObject("Resolution case cannot predate its triggering evaluation.")
        return cls(
            case_id=new_entity_id(),
            current_evaluation=evaluation,
            trigger_reason=trigger,
            status=MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
            revision=1,
            opened_at=at,
            updated_at=at,
            resume_condition=MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED,
        )

    @property
    def candidate_key(self) -> tuple[EntityId, int, EntityId, int]:
        """Exact publication/opportunity snapshot pair this case is about."""
        candidate = self.current_evaluation.candidate
        return (
            candidate.source_item_id,
            candidate.source_item_version,
            candidate.opportunity_id,
            candidate.opportunity_version.value,
        )

    @property
    def case_fingerprint(self) -> str:
        """Stable coalescing key independent of retrieval method and evaluation retries."""
        candidate = self.current_evaluation.candidate
        payload = [
            str(candidate.source_item_id),
            candidate.source_item_version,
            str(candidate.opportunity_id),
            candidate.opportunity_version.value,
        ]
        encoded = json.dumps(payload, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def wake_for_relevant_evidence(
        self,
        *,
        evidence_changed_at: datetime,
        at: datetime,
    ) -> OpportunityMatchResolutionCase:
        """Wake a waiting/resolved case only when evidence postdates its current evaluation."""
        _require_aware(evidence_changed_at)
        _require_aware(at)
        if self.status not in {
            MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
            MatchResolutionCaseStatus.READY_FOR_REEVALUATION,
            MatchResolutionCaseStatus.RESOLVED,
        }:
            return self
        if evidence_changed_at <= self.current_evaluation.evaluated_at:
            return self
        if at < self.updated_at or at < self.current_evaluation.evaluated_at:
            raise InvalidValueObject("Resolution case wake timestamp is stale.")
        if evidence_changed_at > at:
            raise InvalidValueObject("A resolution case cannot be woken by future evidence.")
        return replace(
            self,
            status=MatchResolutionCaseStatus.READY_FOR_REEVALUATION,
            revision=self.revision + 1,
            updated_at=at,
            resume_condition=None,
            closed_at=None,
            closure_rationale=None,
        )

    def defer_reevaluation(
        self,
        *,
        at: datetime,
    ) -> OpportunityMatchResolutionCase:
        """Keep the READY case open while moving it behind other ready cases."""
        _require_aware(at)
        if self.status is not MatchResolutionCaseStatus.READY_FOR_REEVALUATION:
            return self
        if at < self.updated_at:
            raise InvalidValueObject("Resolution case deferral timestamp is stale.")
        return replace(
            self,
            revision=self.revision + 1,
            updated_at=at,
        )

    def refresh(
        self,
        evaluation: OpportunityMatchEvaluation,
        *,
        at: datetime,
    ) -> OpportunityMatchResolutionCase:
        """Attach a materially new unresolved evaluation to this exact candidate pair."""
        if evaluation.candidate.identity_key != self.current_evaluation.candidate.identity_key:
            raise InvariantViolation(
                "MATCH_RESOLUTION_CASE_CANDIDATE_MISMATCH",
                "A resolution case cannot switch to a different candidate snapshot pair.",
            )
        if evaluation.status not in _UNRESOLVED_STATUSES:
            raise InvalidValueObject("Refreshing a resolution case requires unresolved evidence.")
        _require_aware(at)
        if at < self.updated_at or at < evaluation.evaluated_at:
            raise InvalidValueObject("Resolution case refresh timestamp is stale.")
        if evaluation.evaluated_at < self.current_evaluation.evaluated_at:
            raise InvalidValueObject(
                "A resolution case cannot regress to an older evidence evaluation."
            )
        if evaluation.fingerprint == self.current_evaluation.fingerprint:
            if self.status is MatchResolutionCaseStatus.READY_FOR_REEVALUATION:
                return replace(
                    self,
                    status=MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
                    revision=self.revision + 1,
                    updated_at=at,
                    resume_condition=(MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED),
                )
            return self
        return replace(
            self,
            current_evaluation=evaluation,
            trigger_reason=_trigger_for(evaluation.status),
            status=MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
            revision=self.revision + 1,
            updated_at=at,
            resume_condition=MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED,
            closed_at=None,
            closure_rationale=None,
        )

    def resolve(
        self,
        evaluation: OpportunityMatchEvaluation,
        *,
        at: datetime,
        rationale: str,
    ) -> OpportunityMatchResolutionCase:
        """Close the case only after a decisive evaluation of the same candidate pair."""
        if evaluation.candidate.identity_key != self.current_evaluation.candidate.identity_key:
            raise InvariantViolation(
                "MATCH_RESOLUTION_CASE_CANDIDATE_MISMATCH",
                "A resolution case can only be closed by evaluating its exact candidate pair.",
            )
        if evaluation.status not in {
            OpportunityMatchEvaluationStatus.DECISIVE_SAME,
            OpportunityMatchEvaluationStatus.DECISIVE_DISTINCT,
        }:
            raise InvalidValueObject("A resolution case requires a decisive evaluation to resolve.")
        _require_aware(at)
        if at < self.updated_at or at < evaluation.evaluated_at:
            raise InvalidValueObject("Resolution case closure timestamp is stale.")
        if evaluation.evaluated_at < self.current_evaluation.evaluated_at:
            raise InvalidValueObject(
                "A resolution case cannot be closed by an older evidence evaluation."
            )
        return replace(
            self,
            current_evaluation=evaluation,
            status=MatchResolutionCaseStatus.RESOLVED,
            revision=self.revision + 1,
            updated_at=at,
            resume_condition=None,
            closed_at=at,
            closure_rationale=rationale,
        )

    def supersede(
        self,
        evaluation: OpportunityMatchEvaluation,
        *,
        at: datetime,
        rationale: str,
    ) -> OpportunityMatchResolutionCase:
        """Close a case when its candidate snapshots are no longer current."""
        if evaluation.candidate.identity_key != self.current_evaluation.candidate.identity_key:
            raise InvariantViolation(
                "MATCH_RESOLUTION_CASE_CANDIDATE_MISMATCH",
                "A resolution case can only be superseded by its exact candidate pair.",
            )
        if evaluation.status is not OpportunityMatchEvaluationStatus.STALE_CANDIDATE:
            raise InvalidValueObject("Superseding a resolution case requires a stale candidate.")
        _require_aware(at)
        if at < self.updated_at or at < evaluation.evaluated_at:
            raise InvalidValueObject("Resolution case supersession timestamp is stale.")
        if evaluation.evaluated_at < self.current_evaluation.evaluated_at:
            raise InvalidValueObject(
                "A resolution case cannot be superseded by an older evidence evaluation."
            )
        return replace(
            self,
            current_evaluation=evaluation,
            status=MatchResolutionCaseStatus.SUPERSEDED,
            revision=self.revision + 1,
            updated_at=at,
            resume_condition=None,
            closed_at=at,
            closure_rationale=rationale,
        )
