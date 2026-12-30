"""Result contracts for the opportunity-validation profile registry."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)


@dataclass(frozen=True, slots=True)
class OpportunityValidationProfileAdministrationResult:
    """The immutable profile revision persisted by an administrative action."""

    revision: OpportunityValidationProfileRevision


@dataclass(frozen=True, slots=True)
class ListOpportunityValidationProfilesResult:
    """Paginated current profile lifecycle revisions."""

    profiles: tuple[OpportunityValidationProfileRevision, ...]
    total_count: int
    limit: int
    offset: int


@dataclass(frozen=True, slots=True)
class ListOpportunityValidationProfileHistoryResult:
    """Paginated immutable profile revision history."""

    profile_id: EntityId
    revisions: tuple[OpportunityValidationProfileRevision, ...]
    total_count: int
    limit: int
    offset: int


__all__ = [
    "ListOpportunityValidationProfileHistoryResult",
    "ListOpportunityValidationProfilesResult",
    "OpportunityValidationProfileAdministrationResult",
]
