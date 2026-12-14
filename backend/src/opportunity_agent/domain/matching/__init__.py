"""Evidence-based identity matching for canonical opportunities."""

from .entities import CannotLinkConstraint, ConstraintStatus, MatchBasis, OpportunityMatchDecision
from .policies import MatchDecisionPolicy
from .value_objects import DecisionAuthority, MatchCriterion, MatchOutcome

__all__ = [
    "CannotLinkConstraint",
    "ConstraintStatus",
    "DecisionAuthority",
    "MatchBasis",
    "MatchCriterion",
    "MatchDecisionPolicy",
    "MatchOutcome",
    "OpportunityMatchDecision",
]
