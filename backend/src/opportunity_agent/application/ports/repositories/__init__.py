"""Repository ports owned by application workflows."""

from .catalog_repositories import (
    CanonicalOpportunityRepository,
    SourceItemObservationRepository,
    SourceItemRepository,
)
from .job_history_repository import JobHistoryRepository
from .matching_repositories import (
    CannotLinkConstraintRepository,
    MatchCandidateRepository,
    OpportunityMatchDecisionRepository,
)
from .official_page_review_repository import OfficialPageReviewRepository
from .opportunity_page_verification_repository import OpportunityPageVerificationRepository
from .opportunity_validation_assessment_repository import (
    OpportunityValidationAssessmentRepository,
)
from .opportunity_validation_profile_repository import OpportunityValidationProfileRepository
from .source_assertion_repository import SourceAssertionRepository
from .source_discovery_cursor_repository import SourceDiscoveryCursorRepository
from .source_governance_repositories import SourceAuthorizationRepository
from .source_item_deduplication_decision_repository import (
    SourceItemDeduplicationDecisionRepository,
)
from .source_item_validation_assessment_repository import (
    SourceItemValidationAssessmentRepository,
)
from .source_operational_state_repository import SourceOperationalStateRepository

__all__ = [
    "CannotLinkConstraintRepository",
    "CanonicalOpportunityRepository",
    "JobHistoryRepository",
    "MatchCandidateRepository",
    "OpportunityMatchDecisionRepository",
    "OfficialPageReviewRepository",
    "OpportunityPageVerificationRepository",
    "OpportunityValidationAssessmentRepository",
    "OpportunityValidationProfileRepository",
    "SourceAssertionRepository",
    "SourceItemValidationAssessmentRepository",
    "SourceItemDeduplicationDecisionRepository",
    "SourceAuthorizationRepository",
    "SourceDiscoveryCursorRepository",
    "SourceItemObservationRepository",
    "SourceItemRepository",
    "SourceOperationalStateRepository",
]
