"""Repository contract for source-versioned field assessments and assertions."""

from datetime import datetime
from typing import Protocol

from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    ExtractedAssertion,
    FieldAssertionAssessment,
)
from opportunity_agent.domain.assertions.entities.source_field_assessment import (
    SourceFieldAssessment,
)
from opportunity_agent.domain.shared.identifiers import EntityId


class SourceAssertionRepository(Protocol):
    """Persist complete, idempotent analyzer outcomes for one source-item version."""

    async def add_assessments(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
        assessed_at: datetime,
        assessments: tuple[FieldAssertionAssessment, ...],
    ) -> bool:
        """Append one complete extraction batch; return False when it already exists."""
        ...

    async def list_assertions_by_ids(
        self,
        assertion_ids: tuple[EntityId, ...],
    ) -> tuple[ExtractedAssertion, ...]:
        """Read exact immutable assertions and their evidence by stable identifiers."""
        ...

    async def list_field_assessments_by_assertion_ids(
        self,
        assertion_ids: tuple[EntityId, ...],
    ) -> tuple[SourceFieldAssessment, ...]:
        """Read every field outcome for the exact extraction batches behind assertions."""
        ...

    async def list_source_field_assessments(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
    ) -> tuple[SourceFieldAssessment, ...]:
        """Read extraction outcomes with their persisted analyzer batch and assessed time."""
        ...

    async def list_assessments(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
    ) -> tuple[FieldAssertionAssessment, ...]:
        """Read every field outcome and its evidence from one extraction version."""
        ...
