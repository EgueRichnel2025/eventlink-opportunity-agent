"""Result contracts for source-item to canonical-opportunity projection."""

from dataclasses import dataclass
from enum import StrEnum

from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)


class OpportunityProjectionOutcome(StrEnum):
    """Describe the mutation or safe no-op produced by one projection attempt."""

    CREATED = "created"
    UPDATED = "updated"
    UNCHANGED = "unchanged"
    AMBIGUOUS = "ambiguous"
    INSUFFICIENT_EXPLICIT_DATA = "insufficient_explicit_data"
    STALE_SOURCE_VERSION = "stale_source_version"


@dataclass(frozen=True, slots=True)
class ProjectSourceItemOpportunityResult:
    """Projection outcome with the canonical record when one is unambiguous."""

    outcome: OpportunityProjectionOutcome
    opportunity: CanonicalOpportunity | None = None
    candidates: tuple[CanonicalOpportunity, ...] = ()
    reason: str | None = None


__all__ = ["OpportunityProjectionOutcome", "ProjectSourceItemOpportunityResult"]
