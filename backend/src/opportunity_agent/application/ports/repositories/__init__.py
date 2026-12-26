"""Repository ports owned by application workflows."""

from .catalog_repositories import (
    CanonicalOpportunityRepository,
    SourceItemObservationRepository,
    SourceItemRepository,
)
from .matching_repositories import (
    CannotLinkConstraintRepository,
    MatchCandidateRepository,
    OpportunityMatchDecisionRepository,
)
from .official_page_review_repository import OfficialPageReviewRepository
from .opportunity_page_verification_repository import OpportunityPageVerificationRepository
from .source_assertion_repository import SourceAssertionRepository
from .source_discovery_cursor_repository import SourceDiscoveryCursorRepository
from .source_governance_repositories import SourceAuthorizationRepository
from .source_operational_state_repository import SourceOperationalStateRepository

__all__ = [
    "CannotLinkConstraintRepository",
    "CanonicalOpportunityRepository",
    "MatchCandidateRepository",
    "OpportunityMatchDecisionRepository",
    "OfficialPageReviewRepository",
    "OpportunityPageVerificationRepository",
    "SourceAssertionRepository",
    "SourceAuthorizationRepository",
    "SourceDiscoveryCursorRepository",
    "SourceItemObservationRepository",
    "SourceItemRepository",
    "SourceOperationalStateRepository",
]
