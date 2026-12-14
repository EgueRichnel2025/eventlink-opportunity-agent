"""Evidence-based identity matching for canonical opportunities."""

from .entities import CannotLinkConstraint, ConstraintStatus, MatchBasis, OpportunityMatchDecision
from .policies import MatchDecisionPolicy
from .value_objects import (
    CandidateRetrievalMethod,
    DecisionAuthority,
    MatchCandidate,
    MatchCriterion,
    MatchOutcome,
)

__all__ = [
    "CannotLinkConstraint",
    "CandidateRetrievalMethod",
    "ConstraintStatus",
    "DecisionAuthority",
    "MatchBasis",
    "MatchCandidate",
    "MatchCriterion",
    "MatchDecisionPolicy",
    "MatchOutcome",
    "OpportunityMatchDecision",
]
