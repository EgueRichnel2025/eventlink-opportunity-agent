"""Versioned extraction outcome for one field on an immutable source publication."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    FieldAssertionAssessment,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class SourceFieldAssessment:
    """A field assessment bound to its exact source version and analyzer build."""

    source_item_id: EntityId
    source_item_version: int
    analyzer_version: str
    prompt_version: str
    schema_version: str
    assessed_at: datetime
    assessment: FieldAssertionAssessment

    def __post_init__(self) -> None:
        if type(self.source_item_version) is not int or self.source_item_version < 1:
            raise InvalidValueObject("Field assessment source version must be positive.")
        for field in ("analyzer_version", "prompt_version", "schema_version"):
            value = getattr(self, field)
            if type(value) is not str or not value.strip():
                raise InvalidValueObject(f"Field assessment {field} must not be blank.")
            object.__setattr__(self, field, value.strip())
        if self.assessed_at.tzinfo is None or self.assessed_at.utcoffset() is None:
            raise InvalidValueObject("Field assessment timestamp must be timezone-aware.")
        if type(self.assessment) is not FieldAssertionAssessment:
            raise InvalidValueObject("Source field assessment requires a field outcome.")
        for assertion in self.assessment.assertions:
            if (
                assertion.source_item_id != self.source_item_id
                or assertion.source_item_version != self.source_item_version
                or assertion.analyzer_version != self.analyzer_version
                or assertion.prompt_version != self.prompt_version
                or assertion.schema_version != self.schema_version
            ):
                raise InvariantViolation(
                    "FIELD_ASSESSMENT_ASSERTION_BATCH_MISMATCH",
                    "Field assertions must belong to the exact assessed source and extraction "
                    "batch.",
                )
