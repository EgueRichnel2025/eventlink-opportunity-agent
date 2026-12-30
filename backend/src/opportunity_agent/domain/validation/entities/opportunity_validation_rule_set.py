"""Immutable, category-specific required-field and criticality rules."""

import re
from dataclasses import dataclass

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation

_FIELD_PATH = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*$")


@dataclass(frozen=True, slots=True)
class OpportunityValidationRuleSet:
    """One versioned validation profile for one canonical opportunity category."""

    category: str
    version: str
    required_fields: tuple[str, ...]
    critical_fields: tuple[str, ...]

    def __post_init__(self) -> None:
        category = self.category.strip().casefold()
        version = self.version.strip()
        if not category:
            raise InvalidValueObject("Validation rule-set category must not be blank.")
        if not version:
            raise InvalidValueObject("Validation rule-set version must not be blank.")
        object.__setattr__(self, "category", category)
        object.__setattr__(self, "version", version)

        required = self._normalize_fields(self.required_fields, "required_fields")
        critical = self._normalize_fields(self.critical_fields, "critical_fields")
        if not required:
            raise InvalidValueObject("A validation rule set must declare required fields.")
        if not set(critical).issubset(required):
            raise InvalidValueObject(
                "Critical validation fields must be a subset of required fields."
            )
        object.__setattr__(self, "required_fields", required)
        object.__setattr__(self, "critical_fields", critical)

    @staticmethod
    def _normalize_fields(values: tuple[str, ...], name: str) -> tuple[str, ...]:
        if type(values) is not tuple:
            raise InvalidValueObject(f"{name} must be a tuple of field paths.")
        normalized = tuple(value.strip() for value in values)
        if any(not _FIELD_PATH.fullmatch(value) for value in normalized):
            raise InvalidValueObject(f"{name} must contain normalized dotted field paths.")
        if len(set(normalized)) != len(normalized):
            raise InvariantViolation(
                "DUPLICATE_OPPORTUNITY_VALIDATION_RULE_FIELD",
                f"{name} cannot repeat a field path.",
            )
        return normalized


__all__ = ["OpportunityValidationRuleSet"]
