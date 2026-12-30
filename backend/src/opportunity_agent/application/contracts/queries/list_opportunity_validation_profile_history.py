"""Owner-only query for one profile's immutable lifecycle history."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class ListOpportunityValidationProfileHistoryQuery:
    """Paginated history request for an exact validation-profile identity."""

    profile_id: EntityId
    limit: int = 50
    offset: int = 0

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Validation profile history page size must be between 1 and 100.")
        if type(self.offset) is not int or not 0 <= self.offset <= 1_000:
            raise ValueError("Validation profile history offset must be between 0 and 1000.")


__all__ = ["ListOpportunityValidationProfileHistoryQuery"]
