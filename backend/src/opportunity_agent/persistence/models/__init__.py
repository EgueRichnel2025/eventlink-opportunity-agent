"""SQLAlchemy mappings and declarative metadata."""

from .assertions import (
    ExtractedAssertionEvidenceModel,
    ExtractedAssertionModel,
    SourceEvidenceModel,
    SourceFieldAssessmentModel,
)
from .base import Base
from .catalog import (
    CanonicalOpportunityModel,
    CanonicalOpportunitySourceLinkModel,
    CanonicalOpportunityVersionModel,
    SourceItemModel,
    SourceItemObservationModel,
    SourceItemVersionModel,
)
from .matching import (
    CannotLinkConstraintModel,
    CannotLinkConstraintRevisionModel,
    MatchCandidateModel,
    MatchResolutionEvidenceChangeModel,
    OpportunityMatchDecisionModel,
    OpportunityMatchEvaluationModel,
    OpportunityMatchResolutionCaseModel,
    OpportunityMatchResolutionCaseRevisionModel,
)
from .page_verification import (
    OpportunityPageReviewDecisionModel,
    OpportunityPageVerificationModel,
)
from .source_discovery import SourceDiscoveryCursorModel
from .source_governance import (
    SourceAuthorizationModel,
    SourceAuthorizationVersionModel,
    SourceOperationalStateModel,
)

__all__ = [
    "Base",
    "CanonicalOpportunityModel",
    "CanonicalOpportunitySourceLinkModel",
    "CanonicalOpportunityVersionModel",
    "CannotLinkConstraintModel",
    "CannotLinkConstraintRevisionModel",
    "ExtractedAssertionEvidenceModel",
    "ExtractedAssertionModel",
    "MatchCandidateModel",
    "MatchResolutionEvidenceChangeModel",
    "OpportunityMatchDecisionModel",
    "OpportunityMatchEvaluationModel",
    "OpportunityMatchResolutionCaseModel",
    "OpportunityMatchResolutionCaseRevisionModel",
    "OpportunityPageReviewDecisionModel",
    "OpportunityPageVerificationModel",
    "SourceAuthorizationModel",
    "SourceAuthorizationVersionModel",
    "SourceEvidenceModel",
    "SourceFieldAssessmentModel",
    "SourceOperationalStateModel",
    "SourceDiscoveryCursorModel",
    "SourceItemModel",
    "SourceItemObservationModel",
    "SourceItemVersionModel",
]
