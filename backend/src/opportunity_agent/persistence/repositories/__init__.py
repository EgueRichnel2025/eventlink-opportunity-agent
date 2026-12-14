"""SQLAlchemy repository adapters."""

from .catalog import (
    SqlAlchemyCanonicalOpportunityRepository,
    SqlAlchemySourceItemRepository,
)
from .matching import (
    SqlAlchemyCannotLinkConstraintRepository,
    SqlAlchemyMatchCandidateRepository,
    SqlAlchemyOpportunityMatchDecisionRepository,
)
from .source_authorizations import SqlAlchemySourceAuthorizationRepository
from .source_item_observations import SqlAlchemySourceItemObservationRepository

__all__ = [
    "SqlAlchemyCannotLinkConstraintRepository",
    "SqlAlchemyCanonicalOpportunityRepository",
    "SqlAlchemyMatchCandidateRepository",
    "SqlAlchemyOpportunityMatchDecisionRepository",
    "SqlAlchemySourceAuthorizationRepository",
    "SqlAlchemySourceItemObservationRepository",
    "SqlAlchemySourceItemRepository",
]
