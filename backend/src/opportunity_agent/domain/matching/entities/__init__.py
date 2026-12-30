"""Opportunity matching decision entities."""

from .cannot_link_constraint import CannotLinkConstraint, ConstraintStatus
from .match_basis import MatchBasis
from .match_resolution_acquisition_attempt import (
    MatchResolutionAcquisitionAttempt,
    MatchResolutionAcquisitionOutcome,
)
from .match_resolution_evidence_change import MatchResolutionEvidenceChange
from .opportunity_match_decision import OpportunityMatchDecision
from .opportunity_match_evaluation import OpportunityMatchEvaluation
from .opportunity_match_resolution_case import OpportunityMatchResolutionCase
from .opportunity_match_resolution_case_revision import OpportunityMatchResolutionCaseRevision
from .source_item_deduplication_candidate_evaluation import (
    SourceItemDeduplicationCandidateEvaluation,
)
from .source_item_deduplication_decision import SourceItemDeduplicationDecision

__all__ = [
    "CannotLinkConstraint",
    "ConstraintStatus",
    "MatchBasis",
    "MatchResolutionAcquisitionAttempt",
    "MatchResolutionAcquisitionOutcome",
    "MatchResolutionEvidenceChange",
    "OpportunityMatchDecision",
    "OpportunityMatchEvaluation",
    "OpportunityMatchResolutionCase",
    "OpportunityMatchResolutionCaseRevision",
    "SourceItemDeduplicationCandidateEvaluation",
    "SourceItemDeduplicationDecision",
]
