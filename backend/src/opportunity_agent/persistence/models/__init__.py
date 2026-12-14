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

__all__ = [
    "Base",
    "CanonicalOpportunityModel",
    "CanonicalOpportunitySourceLinkModel",
    "CanonicalOpportunityVersionModel",
    "CannotLinkConstraintModel",
    "CannotLinkConstraintRevisionModel",
    "MatchCandidateModel",
    "OpportunityMatchDecisionModel",
    "SourceItemModel",
    "SourceItemObservationModel",
    "SourceItemVersionModel",
]
