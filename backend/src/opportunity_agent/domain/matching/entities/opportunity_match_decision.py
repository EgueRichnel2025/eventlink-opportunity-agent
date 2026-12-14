"""Immutable, auditable decision about whether two opportunities share identity."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from math import isfinite

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.policies.match_decision_policy import (
    MatchDecisionPolicy,
    PairScopedConstraint,
)
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id


@dataclass(frozen=True, slots=True)
class OpportunityMatchDecision:
    """A decision record; an optional similarity score is metadata, never authority."""

    decision_id: EntityId
    opportunity_a_id: EntityId
    opportunity_b_id: EntityId
    outcome: MatchOutcome
    basis: tuple[MatchBasis, ...]
    rationale: str
    decided_by: str
    authority: DecisionAuthority
    decided_at: datetime
    similarity_score: float | None = None

    def __post_init__(self) -> None:
        if self.opportunity_a_id == self.opportunity_b_id:
            raise InvalidValueObject("A match decision requires two different opportunities.")
        if str(self.opportunity_a_id) > str(self.opportunity_b_id):
            first, second = self.opportunity_b_id, self.opportunity_a_id
            object.__setattr__(self, "opportunity_a_id", first)
            object.__setattr__(self, "opportunity_b_id", second)

        if type(self.outcome) is not MatchOutcome:
            raise InvalidValueObject("Match decision outcome must be a MatchOutcome.")
        if type(self.authority) is not DecisionAuthority:
            raise InvalidValueObject("Match decision authority must be a DecisionAuthority.")
        basis = tuple(self.basis)
        if not all(type(item) is MatchBasis for item in basis):
            raise InvalidValueObject("Match decision basis must contain MatchBasis values.")
        if len({(item.criterion, item.assertion_ids) for item in basis}) != len(basis):
            raise InvalidValueObject("A match decision cannot repeat an identical basis.")
        object.__setattr__(self, "basis", basis)

        rationale = self.rationale.strip()
        decided_by = self.decided_by.strip()
        if not rationale:
            raise InvalidValueObject("Match decision rationale must not be blank.")
        if not decided_by:
            raise InvalidValueObject("Match decision actor must not be blank.")
        object.__setattr__(self, "rationale", rationale)
        object.__setattr__(self, "decided_by", decided_by)

        if self.decided_at.tzinfo is None or self.decided_at.utcoffset() is None:
            raise InvalidValueObject("Match decision timestamp must be timezone-aware.")

        if self.similarity_score is not None:
            if (
                type(self.similarity_score) not in (int, float)
                or not isfinite(self.similarity_score)
                or not 0 <= self.similarity_score <= 1
            ):
                raise InvalidValueObject(
                    "Similarity score must be a finite number from zero to one."
                )
            score_exponent = Decimal(str(self.similarity_score)).normalize().as_tuple().exponent
            if not isinstance(score_exponent, int) or score_exponent < -18:
                raise InvalidValueObject("Similarity score supports at most 18 decimal places.")
            object.__setattr__(self, "similarity_score", float(self.similarity_score))

        MatchDecisionPolicy.validate(self.outcome, self.basis)

    @classmethod
    def create(
        cls,
        *,
        opportunity_a_id: EntityId,
        opportunity_b_id: EntityId,
        outcome: MatchOutcome,
        basis: tuple[MatchBasis, ...],
        rationale: str,
        decided_by: str,
        authority: DecisionAuthority,
        at: datetime,
        similarity_score: float | None = None,
        cannot_link_constraints: tuple[PairScopedConstraint, ...],
    ) -> OpportunityMatchDecision:
        """Create a decision after checking evidence and active pair constraints."""
        MatchDecisionPolicy.validate_pair_constraints(
            outcome=outcome,
            opportunity_a_id=opportunity_a_id,
            opportunity_b_id=opportunity_b_id,
            cannot_link_constraints=cannot_link_constraints,
        )
        return cls(
            decision_id=new_entity_id(),
            opportunity_a_id=opportunity_a_id,
            opportunity_b_id=opportunity_b_id,
            outcome=outcome,
            basis=basis,
            rationale=rationale,
            decided_by=decided_by,
            authority=authority,
            decided_at=at,
            similarity_score=similarity_score,
        )
