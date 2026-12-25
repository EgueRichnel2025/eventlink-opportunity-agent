"""Evidence-based identity matching for canonical opportunities."""

from .entities import (
    CannotLinkConstraint,
    ConstraintStatus,
    MatchBasis,
    MatchResolutionEvidenceChange,
    OpportunityMatchDecision,
    OpportunityMatchEvaluation,
    OpportunityMatchResolutionCase,
)
from .policies import MatchDecisionPolicy
from .value_objects import (
    CandidateRetrievalMethod,
    DecisionAuthority,
    MatchCandidate,
    MatchCriterion,
    MatchOutcome,
    MatchResolutionCaseStatus,
    MatchResolutionResumeCondition,
    MatchResolutionTriggerReason,
    OpportunityMatchEvaluationStatus,
)

__all__ = [
    "CannotLinkConstraint",
    "CandidateRetrievalMethod",
    "ConstraintStatus",
    "DecisionAuthority",
    "MatchBasis",
    "MatchResolutionEvidenceChange",
    "MatchCandidate",
    "MatchCriterion",
    "MatchDecisionPolicy",
    "MatchOutcome",
    "OpportunityMatchDecision",
    "OpportunityMatchEvaluation",
    "OpportunityMatchEvaluationStatus",
    "OpportunityMatchResolutionCase",
    "MatchResolutionCaseStatus",
    "MatchResolutionResumeCondition",
    "MatchResolutionTriggerReason",
]
