"""Validated owner-only query for the current validation-profile registry."""

from dataclasses import dataclass

from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)


@dataclass(frozen=True, slots=True)
class ListOpportunityValidationProfilesQuery:
    """Paginated filter for current profile lifecycle revisions."""

    limit: int = 50
    offset: int = 0
    category: str | None = None
    context_key: str | None = None
    status: OpportunityValidationProfileStatus | None = None

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Validation profile page size must be between 1 and 100.")
        if type(self.offset) is not int or not 0 <= self.offset <= 10_000:
            raise ValueError("Validation profile offset must be between 0 and 10000.")
        if self.status is not None and type(self.status) is not OpportunityValidationProfileStatus:
            raise ValueError("Validation profile status must be a declared lifecycle status.")
        if self.category is not None:
            category = self.category.strip().casefold()
            if not category:
                raise ValueError("Validation profile category filter must not be blank.")
            object.__setattr__(self, "category", category)
        if self.context_key is not None:
            context_key = self.context_key.strip().casefold()
            if not context_key:
                raise ValueError("Validation profile context filter must not be blank.")
            object.__setattr__(self, "context_key", context_key)


__all__ = ["ListOpportunityValidationProfilesQuery"]
