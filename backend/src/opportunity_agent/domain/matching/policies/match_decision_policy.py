"""Evidence requirements for recording opportunity identity decisions."""

from typing import Protocol

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.matching.value_objects.match_criterion import MatchCriterion
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId


class PairScopedConstraint(Protocol):
    """Structural contract for a durable constraint that applies to one pair."""

    def applies_to(self, opportunity_a_id: EntityId, opportunity_b_id: EntityId) -> bool:
        """Return whether the unordered pair is currently blocked."""
        ...


class MatchDecisionPolicy:
    """Reject identity outcomes that lack decisive, traceable evidence."""

    _SAME_DECISIVE = frozenset(
        {
            MatchCriterion.SAME_TRUSTED_EVENT_IDENTIFIER,
            MatchCriterion.SAME_CANONICAL_EVENT_URL,
        }
    )
    _SAME_CORROBORATING = frozenset(
        {
            MatchCriterion.SAME_ORGANIZER_REFERENCE,
            MatchCriterion.SAME_OCCURRENCE_WINDOW,
        }
    )
    _DISTINCT_DECISIVE = frozenset(
        {
            MatchCriterion.CONFLICTING_TRUSTED_EVENT_IDENTIFIERS,
            MatchCriterion.CONFLICTING_OCCURRENCE_IDENTIFIERS,
            MatchCriterion.EXPLICITLY_DISTINCT_DECLARATIONS,
        }
    )
    _CANNOT_LINK = frozenset(
        {
            MatchCriterion.INSUFFICIENT_TRUSTED_EVIDENCE,
            MatchCriterion.UNRESOLVED_IDENTITY,
            MatchCriterion.SOURCE_GOVERNANCE_BLOCKED,
        }
    )

    @classmethod
    def has_decisive_distinction(cls, basis: tuple[MatchBasis, ...]) -> bool:
        """Return true only when the basis explicitly establishes distinct identity."""
        return bool({item.criterion for item in basis} & cls._DISTINCT_DECISIVE)

    @classmethod
    def has_decisive_same_identity(cls, basis: tuple[MatchBasis, ...]) -> bool:
        """Return true only for a trusted identity anchor or corroborated occurrence."""
        criteria = {item.criterion for item in basis}
        return bool(criteria & cls._SAME_DECISIVE) or criteria >= cls._SAME_CORROBORATING

    @classmethod
    def validate_pair_constraints(
        cls,
        *,
        outcome: MatchOutcome,
        opportunity_a_id: EntityId,
        opportunity_b_id: EntityId,
        cannot_link_constraints: tuple[PairScopedConstraint, ...],
    ) -> None:
        """Prevent an automatic same-identity decision for an active forbidden pair."""
        if outcome is not MatchOutcome.SAME_OPPORTUNITY:
            return
        if any(
            constraint.applies_to(opportunity_a_id, opportunity_b_id)
            for constraint in cannot_link_constraints
        ):
            raise InvariantViolation(
                "MATCH_BLOCKED_BY_CANNOT_LINK_CONSTRAINT",
                "An active pair-specific cannot-link constraint blocks this automatic match.",
            )

    @classmethod
    def validate(cls, outcome: MatchOutcome, basis: tuple[MatchBasis, ...]) -> None:
        """Validate the claimed outcome without consulting similarity scores."""
        if type(outcome) is not MatchOutcome:
            raise InvariantViolation(
                "INVALID_MATCH_OUTCOME",
                "A match decision must use a supported MatchOutcome.",
            )
        if not basis:
            raise InvariantViolation(
                "MATCH_DECISION_REQUIRES_BASIS",
                "A match decision must cite at least one structured evidence basis.",
            )
        criteria = {item.criterion for item in basis}

        has_same_decisive = bool(criteria & cls._SAME_DECISIVE)
        has_same_composite = criteria >= cls._SAME_CORROBORATING
        has_distinct_decisive = bool(criteria & cls._DISTINCT_DECISIVE)

        if outcome is MatchOutcome.SAME_OPPORTUNITY:
            if (
                has_distinct_decisive
                or bool(criteria & cls._CANNOT_LINK)
                or not (has_same_decisive or has_same_composite)
            ):
                raise InvariantViolation(
                    "SAME_MATCH_REQUIRES_IDENTITY_EVIDENCE",
                    "Same-opportunity decisions require a shared trusted event identifier, "
                    "a shared canonical event URL, or both a shared organizer reference "
                    "and a matching occurrence window, with no decisive contradiction.",
                )
        elif outcome is MatchOutcome.DISTINCT_OPPORTUNITY:
            if (
                has_same_decisive
                or has_same_composite
                or bool(criteria & cls._CANNOT_LINK)
                or not has_distinct_decisive
            ):
                raise InvariantViolation(
                    "DISTINCT_MATCH_REQUIRES_CONTRADICTION",
                    "Distinct-opportunity decisions require explicit contradictory identity "
                    "evidence and cannot coexist with decisive same-identity evidence.",
                )
        elif outcome is MatchOutcome.CANNOT_LINK and (
            not criteria & cls._CANNOT_LINK
            or has_same_decisive
            or has_same_composite
            or has_distinct_decisive
        ):
            raise InvariantViolation(
                "CANNOT_LINK_REQUIRES_BLOCKING_REASON",
                "Cannot-link decisions require unresolved identity, insufficient "
                "trusted evidence, or a source-governance block, without decisive "
                "same-identity or distinctness evidence.",
            )
