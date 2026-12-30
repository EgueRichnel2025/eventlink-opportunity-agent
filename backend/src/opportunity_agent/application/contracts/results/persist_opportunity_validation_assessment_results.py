"""Result contract for persisting one immutable opportunity validation assessment."""

from dataclasses import dataclass

from opportunity_agent.domain.validation.entities.opportunity_validation_assessment import (
    OpportunityValidationAssessment,
)


@dataclass(frozen=True, slots=True)
class PersistOpportunityValidationAssessmentResult:
    """Return the assessment snapshot after its successful append."""

    assessment: OpportunityValidationAssessment
    persisted: bool
