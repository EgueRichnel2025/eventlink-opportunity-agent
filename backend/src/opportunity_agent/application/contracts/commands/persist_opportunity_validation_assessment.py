"""Command to persist a fully validated, version-bound opportunity assessment."""

from dataclasses import dataclass

from opportunity_agent.domain.validation.entities.opportunity_validation_assessment import (
    OpportunityValidationAssessment,
)


@dataclass(frozen=True, slots=True)
class PersistOpportunityValidationAssessmentCommand:
    """Persist one assessment after independently confirming its source authority inputs."""

    assessment: OpportunityValidationAssessment
