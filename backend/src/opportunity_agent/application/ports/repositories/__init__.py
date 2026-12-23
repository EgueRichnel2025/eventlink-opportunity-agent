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
from .source_assertion_repository import SourceAssertionRepository
from .source_discovery_cursor_repository import SourceDiscoveryCursorRepository
from .source_governance_repositories import SourceAuthorizationRepository
from .source_operational_state_repository import SourceOperationalStateRepository

__all__ = [
    "CannotLinkConstraintRepository",
    "CanonicalOpportunityRepository",
    "MatchCandidateRepository",
    "OpportunityMatchDecisionRepository",
    "SourceAssertionRepository",
    "SourceAuthorizationRepository",
    "SourceDiscoveryCursorRepository",
    "SourceItemObservationRepository",
    "SourceItemRepository",
    "SourceOperationalStateRepository",
]
