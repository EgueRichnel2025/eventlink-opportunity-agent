"""SQLAlchemy repository adapters."""

from .catalog import (
    SqlAlchemyCanonicalOpportunityRepository,
    SqlAlchemySourceItemRepository,
)
from .himalayas_listing_statuses import SqlAlchemyHimalayasListingStatusRepository
from .job_history import SqlAlchemyJobHistoryRepository
from .matching import (
    SqlAlchemyCannotLinkConstraintRepository,
    SqlAlchemyMatchCandidateRepository,
    SqlAlchemyOpportunityMatchDecisionRepository,
)
from .official_page_reviews import SqlAlchemyOfficialPageReviewRepository
from .opportunity_validation_assessments import (
    SqlAlchemyOpportunityValidationAssessmentRepository,
)
from .source_assertions import SqlAlchemySourceAssertionRepository
from .source_authorizations import SqlAlchemySourceAuthorizationRepository
from .source_discovery_cursors import SqlAlchemySourceDiscoveryCursorRepository
from .source_item_deduplication_decisions import SqlAlchemySourceItemDeduplicationDecisionRepository
from .source_item_observations import SqlAlchemySourceItemObservationRepository

__all__ = [
    "SqlAlchemyJobHistoryRepository",
    "SqlAlchemyHimalayasListingStatusRepository",
    "SqlAlchemyOfficialPageReviewRepository",
    "SqlAlchemyOpportunityValidationAssessmentRepository",
    "SqlAlchemyCannotLinkConstraintRepository",
    "SqlAlchemyCanonicalOpportunityRepository",
    "SqlAlchemyMatchCandidateRepository",
    "SqlAlchemyOpportunityMatchDecisionRepository",
    "SqlAlchemySourceAssertionRepository",
    "SqlAlchemySourceAuthorizationRepository",
    "SqlAlchemySourceDiscoveryCursorRepository",
    "SqlAlchemySourceItemObservationRepository",
    "SqlAlchemySourceItemDeduplicationDecisionRepository",
    "SqlAlchemySourceItemRepository",
]
