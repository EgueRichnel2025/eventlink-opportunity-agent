"""Repository contract for append-only pre-canonical Source Item validation decisions."""

from typing import Protocol

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.source_item_validation_assessment import (
    SourceItemValidationAssessment,
)


class SourceItemValidationAssessmentRepository(Protocol):
    """Persist idempotent validation snapshots without a CanonicalOpportunity dependency."""

    async def add_or_get(
        self,
        assessment: SourceItemValidationAssessment,
    ) -> tuple[SourceItemValidationAssessment, bool]:
        """Append one decision or return the identical prior decision for its evaluation key."""
        ...

    async def get_by_evaluation_key(
        self,
        evaluation_key: str,
    ) -> SourceItemValidationAssessment | None:
        """Return the immutable decision identified by its deterministic input key."""
        ...

    async def list_for_source_item(
        self,
        source_item_id: EntityId,
        source_item_version: int,
        *,
        limit: int,
        offset: int,
    ) -> tuple[tuple[SourceItemValidationAssessment, ...], int]:
        """Return append-only assessment history for one exact source-item version."""
        ...


__all__ = ["SourceItemValidationAssessmentRepository"]
