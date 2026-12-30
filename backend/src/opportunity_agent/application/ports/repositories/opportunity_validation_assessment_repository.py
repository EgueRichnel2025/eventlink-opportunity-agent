"""Repository contract for immutable canonical opportunity evidence assessments."""

from typing import Protocol

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_assessment import (
    OpportunityValidationAssessment,
)


class OpportunityValidationAssessmentRepository(Protocol):
    """Append and inspect version-bound evidence validation history."""

    async def add(self, assessment: OpportunityValidationAssessment) -> None:
        """Persist one immutable assessment after validating its canonical version link."""
        ...

    async def list_for_opportunity(
        self,
        opportunity_id: EntityId,
        *,
        opportunity_version: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[OpportunityValidationAssessment, ...]:
        """Return newest assessment snapshots for one canonical opportunity."""
        ...
