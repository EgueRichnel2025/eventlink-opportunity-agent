"""PostgreSQL persistence adapters for application-owned ports."""

from .database import (
    DatabasePoolSettings,
    create_async_session_factory,
    create_postgres_async_engine,
)
from .models import Base
from .repositories import (
    SqlAlchemyCannotLinkConstraintRepository,
    SqlAlchemyMatchCandidateRepository,
    SqlAlchemyOpportunityMatchDecisionRepository,
)
from .transactions import SqlAlchemyMatchingUnitOfWork

__all__ = [
    "Base",
    "DatabasePoolSettings",
    "SqlAlchemyCannotLinkConstraintRepository",
    "SqlAlchemyMatchCandidateRepository",
    "SqlAlchemyMatchingUnitOfWork",
    "SqlAlchemyOpportunityMatchDecisionRepository",
    "create_async_session_factory",
    "create_postgres_async_engine",
]
