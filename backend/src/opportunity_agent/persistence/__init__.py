"""PostgreSQL persistence adapters for application-owned ports."""

from .database import (
    DatabasePoolSettings,
    create_async_session_factory,
    create_postgres_async_engine,
)
from .models import Base
from .repositories import (
    SqlAlchemyCannotLinkConstraintRepository,
    SqlAlchemyCanonicalOpportunityRepository,
    SqlAlchemyMatchCandidateRepository,
    SqlAlchemyOpportunityMatchDecisionRepository,
    SqlAlchemySourceAssertionRepository,
    SqlAlchemySourceAuthorizationRepository,
    SqlAlchemySourceDiscoveryCursorRepository,
    SqlAlchemySourceItemObservationRepository,
    SqlAlchemySourceItemRepository,
)
from .transactions import (
    SqlAlchemyCatalogUnitOfWork,
    SqlAlchemyJobHistoryUnitOfWork,
    SqlAlchemyMatchingUnitOfWork,
    SqlAlchemySourceAssertionUnitOfWork,
)

__all__ = [
    "Base",
    "DatabasePoolSettings",
    "SqlAlchemyCannotLinkConstraintRepository",
    "SqlAlchemyCanonicalOpportunityRepository",
    "SqlAlchemyCatalogUnitOfWork",
    "SqlAlchemyJobHistoryUnitOfWork",
    "SqlAlchemyMatchCandidateRepository",
    "SqlAlchemyMatchingUnitOfWork",
    "SqlAlchemyOpportunityMatchDecisionRepository",
    "SqlAlchemySourceAssertionRepository",
    "SqlAlchemySourceAssertionUnitOfWork",
    "SqlAlchemySourceAuthorizationRepository",
    "SqlAlchemySourceDiscoveryCursorRepository",
    "SqlAlchemySourceItemObservationRepository",
    "SqlAlchemySourceItemRepository",
    "create_async_session_factory",
    "create_postgres_async_engine",
]
