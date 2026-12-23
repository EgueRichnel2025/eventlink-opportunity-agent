"""Validated read query for source publications displayed by a client application."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class ListSourceItemsQuery:
    """Paginated, source-scoped request for approved publication display."""

    source_id: EntityId
    limit: int = 20
    offset: int = 0
    search: str | None = None

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 50:
            raise ValueError("Source item page size must be between 1 and 50.")
        if type(self.offset) is not int or not 0 <= self.offset <= 10_000:
            raise ValueError("Source item offset must be between 0 and 10000.")
        if self.search is not None:
            normalized = self.search.strip()
            if len(normalized) > 120:
                raise ValueError("Source item search must not exceed 120 characters.")
            object.__setattr__(self, "search", normalized or None)


__all__ = ["ListSourceItemsQuery"]
