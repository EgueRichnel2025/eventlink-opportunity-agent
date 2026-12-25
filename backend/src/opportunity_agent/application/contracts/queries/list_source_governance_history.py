"""Validated query for an immutable source governance decision history."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class ListSourceGovernanceHistoryQuery:
    """Paginated, source-scoped read of past governance decisions."""

    source_id: EntityId
    limit: int = 50
    offset: int = 0

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Source history page size must be between 1 and 100.")
        if type(self.offset) is not int or not 0 <= self.offset <= 1_000:
            raise ValueError("Source history offset must be between 0 and 1000.")


__all__ = ["ListSourceGovernanceHistoryQuery"]
