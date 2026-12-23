"""SQLAlchemy mappings and declarative metadata."""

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
    OpportunityMatchDecisionModel,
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
    "MatchCandidateModel",
    "OpportunityMatchDecisionModel",
    "SourceAuthorizationModel",
    "SourceAuthorizationVersionModel",
    "SourceOperationalStateModel",
    "SourceDiscoveryCursorModel",
    "SourceItemModel",
    "SourceItemObservationModel",
    "SourceItemVersionModel",
]
