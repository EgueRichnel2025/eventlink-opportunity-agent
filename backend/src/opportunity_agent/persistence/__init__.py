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
    SqlAlchemySourceItemObservationRepository,
    SqlAlchemySourceItemRepository,
)
from .transactions import SqlAlchemyCatalogUnitOfWork, SqlAlchemyMatchingUnitOfWork

__all__ = [
    "Base",
    "DatabasePoolSettings",
    "SqlAlchemyCannotLinkConstraintRepository",
    "SqlAlchemyCanonicalOpportunityRepository",
    "SqlAlchemyCatalogUnitOfWork",
    "SqlAlchemyMatchCandidateRepository",
    "SqlAlchemyMatchingUnitOfWork",
    "SqlAlchemyOpportunityMatchDecisionRepository",
    "SqlAlchemySourceItemObservationRepository",
    "SqlAlchemySourceItemRepository",
    "create_async_session_factory",
    "create_postgres_async_engine",
]
