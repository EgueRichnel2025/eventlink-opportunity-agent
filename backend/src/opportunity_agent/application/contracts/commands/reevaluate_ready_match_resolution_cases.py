"""Bounded request to re-evaluate durable identity cases made ready by new evidence."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReevaluateReadyMatchResolutionCasesCommand:
    """Process at most one bounded page of ready cases."""

    limit: int = 50

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Ready resolution case limit must be between 1 and 100.")


__all__ = ["ReevaluateReadyMatchResolutionCasesCommand"]
