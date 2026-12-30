"""Result contract for the per-Source-Item validation decision."""

from dataclasses import dataclass

from opportunity_agent.domain.validation.entities.source_item_validation_assessment import (
    SourceItemValidationAssessment,
)


@dataclass(frozen=True, slots=True)
class EvaluateSourceItemValidationResult:
    """Return the immutable decision and whether this call appended it."""

    assessment: SourceItemValidationAssessment
    created: bool


__all__ = ["EvaluateSourceItemValidationResult"]
