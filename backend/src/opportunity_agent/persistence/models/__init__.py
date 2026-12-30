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
from .job_history import JobExecutionEventModel, JobRunModel
from .matching import (
    CannotLinkConstraintModel,
    CannotLinkConstraintRevisionModel,
    MatchCandidateModel,
    MatchResolutionAcquisitionAttemptModel,
    MatchResolutionEvidenceChangeModel,
    OpportunityMatchDecisionModel,
    OpportunityMatchEvaluationModel,
    OpportunityMatchResolutionCaseModel,
    OpportunityMatchResolutionCaseRevisionModel,
)
from .official_verification import OfficialOpportunityPageReviewModel
from .opportunity_validation import OpportunityValidationAssessmentModel
from .opportunity_validation_profiles import (
    OpportunityValidationProfileModel,
    OpportunityValidationProfileRevisionModel,
)
from .process_heartbeat import ProcessHeartbeatModel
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
from .source_item_deduplication import SourceItemDeduplicationDecisionModel
from .source_item_validation import SourceItemValidationAssessmentModel

__all__ = [
    "Base",
    "CanonicalOpportunityModel",
    "CanonicalOpportunitySourceLinkModel",
    "CanonicalOpportunityVersionModel",
    "CannotLinkConstraintModel",
    "CannotLinkConstraintRevisionModel",
    "ExtractedAssertionEvidenceModel",
    "ExtractedAssertionModel",
    "JobExecutionEventModel",
    "JobRunModel",
    "ProcessHeartbeatModel",
    "MatchCandidateModel",
    "MatchResolutionAcquisitionAttemptModel",
    "MatchResolutionEvidenceChangeModel",
    "OpportunityMatchDecisionModel",
    "OpportunityMatchEvaluationModel",
    "OpportunityMatchResolutionCaseModel",
    "OpportunityMatchResolutionCaseRevisionModel",
    "OfficialOpportunityPageReviewModel",
    "OpportunityPageReviewDecisionModel",
    "OpportunityPageVerificationModel",
    "OpportunityValidationAssessmentModel",
    "OpportunityValidationProfileModel",
    "OpportunityValidationProfileRevisionModel",
    "SourceAuthorizationModel",
    "SourceAuthorizationVersionModel",
    "SourceEvidenceModel",
    "SourceFieldAssessmentModel",
    "SourceItemValidationAssessmentModel",
    "SourceItemDeduplicationDecisionModel",
    "SourceOperationalStateModel",
    "SourceDiscoveryCursorModel",
    "SourceItemModel",
    "SourceItemObservationModel",
    "SourceItemVersionModel",
]
