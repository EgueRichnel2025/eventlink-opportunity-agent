"""Validated read query for source publications displayed by a client application."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class ListSourceItemsQuery:
    """Paginated request over operator-configured sources approved for display."""

    source_ids: tuple[EntityId, ...]
    limit: int = 20
    offset: int = 0
    search: str | None = None

    def __post_init__(self) -> None:
        normalized_source_ids = tuple(dict.fromkeys(self.source_ids))
        if not normalized_source_ids:
            raise ValueError("At least one configured source ID is required.")
        if len(normalized_source_ids) != len(self.source_ids):
            raise ValueError("Catalog source IDs must be unique.")
        object.__setattr__(self, "source_ids", normalized_source_ids)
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
