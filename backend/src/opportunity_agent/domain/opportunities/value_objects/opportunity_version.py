"""Positive, monotonically increasing version for canonical opportunities."""

from __future__ import annotations

from dataclasses import dataclass

from opportunity_agent.domain.shared.errors import InvalidValueObject


def _is_positive_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


@dataclass(frozen=True, order=True, slots=True)
class OpportunityVersion:
    """A canonical opportunity revision number starting at one."""

    value: int

    def __post_init__(self) -> None:
        if not _is_positive_integer(self.value):
            raise InvalidValueObject("Opportunity version must be a positive integer.")

    def next(self) -> OpportunityVersion:
        return OpportunityVersion(self.value + 1)
