"""Validated pagination for the owner-only open identity case queue."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ListOpenMatchResolutionCasesQuery:
    """Read waiting and ready identity cases without triggering background work."""

    limit: int = 50
    offset: int = 0

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Open resolution case page size must be between 1 and 100.")
        if type(self.offset) is not int or not 0 <= self.offset <= 10_000:
            raise ValueError("Open resolution case offset must be between 0 and 10000.")


__all__ = ["ListOpenMatchResolutionCasesQuery"]
