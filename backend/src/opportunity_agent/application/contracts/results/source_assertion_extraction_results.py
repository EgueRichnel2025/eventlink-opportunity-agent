"""Result of one governed source-item assertion extraction batch."""

from dataclasses import dataclass

from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    FieldAssertionAssessment,
)


@dataclass(frozen=True, slots=True)
class ExtractSourceItemAssertionsResult:
    """Field assessments and whether this invocation created their durable batch."""

    assessments: tuple[FieldAssertionAssessment, ...]
    persisted: bool
    analyzer_version: str
    prompt_version: str
    schema_version: str
