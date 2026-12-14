"""Durable, symmetric identity-separation constraints for opportunity pairs."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)
from opportunity_agent.domain.matching.policies.match_decision_policy import (
    MatchDecisionPolicy,
)
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id


class ConstraintStatus(StrEnum):
    """Current state of one immutable constraint revision."""

    ACTIVE = "active"
    RELEASED = "released"


def _canonical_pair(first: EntityId, second: EntityId) -> tuple[EntityId, EntityId]:
    if first == second:
        raise InvalidValueObject("A cannot-link constraint requires two different opportunities.")
    return (first, second) if str(first) < str(second) else (second, first)


def _require_aware(value: datetime, field: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject(f"{field} must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class CannotLinkConstraint:
    """One immutable revision of a durable pair-specific identity prohibition.

    A durable constraint is created only from an evidence-backed
    DISTINCT_OPPORTUNITY decision. A temporary CANNOT_LINK decision (unknown
    identity, insufficient evidence, or governance block) is not promoted to
    a permanent separation rule.
    """

    constraint_id: EntityId
    revision_id: EntityId
    opportunity_a_id: EntityId
    opportunity_b_id: EntityId
    version: int
    status: ConstraintStatus
    source_decision_id: EntityId
    rationale: str
    recorded_at: datetime
    previous_revision_id: EntityId | None = None

    def __post_init__(self) -> None:
        first, second = _canonical_pair(self.opportunity_a_id, self.opportunity_b_id)
        object.__setattr__(self, "opportunity_a_id", first)
        object.__setattr__(self, "opportunity_b_id", second)
        if type(self.version) is not int or self.version < 1:
            raise InvalidValueObject("Cannot-link constraint version must be a positive integer.")
        if type(self.status) is not ConstraintStatus:
            raise InvalidValueObject("Cannot-link constraint status must be a ConstraintStatus.")
        if self.version == 1 and self.previous_revision_id is not None:
            raise InvariantViolation(
                "INITIAL_CONSTRAINT_HAS_PREDECESSOR",
                "The initial cannot-link constraint revision cannot have a predecessor.",
            )
        if self.version > 1 and self.previous_revision_id is None:
            raise InvariantViolation(
                "CONSTRAINT_REVISION_MISSING_PREDECESSOR",
                "A revised cannot-link constraint must identify its prior revision.",
            )
        rationale = self.rationale.strip()
        if not rationale:
            raise InvalidValueObject("Cannot-link constraint rationale must not be blank.")
        object.__setattr__(self, "rationale", rationale)
        _require_aware(self.recorded_at, "recorded_at")

    @classmethod
    def from_decision(
        cls,
        decision: OpportunityMatchDecision,
        *,
        rationale: str,
    ) -> CannotLinkConstraint:
        """Create an active constraint from a decisive distinctness decision."""
        if decision.outcome is not MatchOutcome.DISTINCT_OPPORTUNITY:
            raise InvariantViolation(
                "CANNOT_LINK_REQUIRES_DISTINCT_DECISION",
                "A durable cannot-link constraint requires a DISTINCT_OPPORTUNITY decision; "
                "a temporary CANNOT_LINK result is not sufficient.",
            )
        if not MatchDecisionPolicy.has_decisive_distinction(decision.basis):
            raise InvariantViolation(
                "CANNOT_LINK_REQUIRES_DISTINCT_EVIDENCE",
                "A durable cannot-link constraint requires explicit contradictory "
                "identity evidence.",
            )
        return cls(
            constraint_id=new_entity_id(),
            revision_id=new_entity_id(),
            opportunity_a_id=decision.opportunity_a_id,
            opportunity_b_id=decision.opportunity_b_id,
            version=1,
            status=ConstraintStatus.ACTIVE,
            source_decision_id=decision.decision_id,
            rationale=rationale,
            recorded_at=decision.decided_at,
        )

    @classmethod
    def release(
        cls,
        current: CannotLinkConstraint,
        *,
        reevaluation: OpportunityMatchDecision,
        rationale: str,
        at: datetime,
    ) -> CannotLinkConstraint:
        """Record a new RELEASED revision after decisive same-identity evidence."""
        if current.status is not ConstraintStatus.ACTIVE:
            raise InvariantViolation(
                "CANNOT_LINK_CONSTRAINT_NOT_ACTIVE",
                "Only an active cannot-link constraint can be released.",
            )
        if reevaluation.outcome is not MatchOutcome.SAME_OPPORTUNITY:
            raise InvariantViolation(
                "CONSTRAINT_RELEASE_REQUIRES_SAME_DECISION",
                "Releasing a cannot-link constraint requires a SAME_OPPORTUNITY re-evaluation.",
            )
        reevaluated_pair = _canonical_pair(
            reevaluation.opportunity_a_id,
            reevaluation.opportunity_b_id,
        )
        if reevaluated_pair != (current.opportunity_a_id, current.opportunity_b_id):
            raise InvariantViolation(
                "CONSTRAINT_RELEASE_PAIR_MISMATCH",
                "The re-evaluation must concern the exact constrained opportunity pair.",
            )
        if not MatchDecisionPolicy.has_decisive_same_identity(reevaluation.basis):
            raise InvariantViolation(
                "CONSTRAINT_RELEASE_REQUIRES_IDENTITY_EVIDENCE",
                "A cannot-link constraint can only be released with decisive shared "
                "identity evidence.",
            )
        _require_aware(at, "at")
        if at < current.recorded_at:
            raise InvalidValueObject(
                "Constraint release timestamp cannot precede its current revision."
            )
        if at < reevaluation.decided_at:
            raise InvalidValueObject(
                "Constraint release timestamp cannot precede its re-evaluation."
            )
        return cls(
            constraint_id=current.constraint_id,
            revision_id=new_entity_id(),
            opportunity_a_id=current.opportunity_a_id,
            opportunity_b_id=current.opportunity_b_id,
            version=current.version + 1,
            status=ConstraintStatus.RELEASED,
            source_decision_id=reevaluation.decision_id,
            rationale=rationale,
            recorded_at=at,
            previous_revision_id=current.revision_id,
        )

    def applies_to(self, opportunity_a_id: EntityId, opportunity_b_id: EntityId) -> bool:
        """Return true for the exact unordered pair while this revision is active."""
        if self.status is not ConstraintStatus.ACTIVE:
            return False
        try:
            pair = _canonical_pair(opportunity_a_id, opportunity_b_id)
        except InvalidValueObject:
            return False
        return pair == (self.opportunity_a_id, self.opportunity_b_id)

    @property
    def is_active(self) -> bool:
        """Whether this revision currently blocks automatic matching."""
        return self.status is ConstraintStatus.ACTIVE
