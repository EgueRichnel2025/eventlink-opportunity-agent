"""Evidence-based identity matching for canonical opportunities."""

from .entities import MatchBasis, OpportunityMatchDecision
from .policies import MatchDecisionPolicy
from .value_objects import DecisionAuthority, MatchCriterion, MatchOutcome

__all__ = [
    "DecisionAuthority",
    "MatchBasis",
    "MatchCriterion",
    "MatchDecisionPolicy",
    "MatchOutcome",
    "OpportunityMatchDecision",
]
