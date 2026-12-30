"""Repository contract for immutable pre-canonical identity decisions."""

from typing import Protocol

from opportunity_agent.domain.matching.entities.source_item_deduplication_decision import (
    SourceItemDeduplicationDecision,
)
from opportunity_agent.domain.shared.identifiers import EntityId


class SourceItemDeduplicationDecisionRepository(Protocol):
    """Append-only, idempotent decisions for one exact Source Item version."""

    async def add_or_get(
        self,
        decision: SourceItemDeduplicationDecision,
    ) -> tuple[SourceItemDeduplicationDecision, bool]:
        """Append one decision or return the identical prior result for its evaluation key."""
        ...

    async def get_by_evaluation_key(
        self,
        evaluation_key: str,
    ) -> SourceItemDeduplicationDecision | None:
        """Return the immutable decision identified by its deterministic input key."""
        ...

    async def list_for_source_item(
        self,
        source_item_id: EntityId,
        source_item_version: int,
        *,
        limit: int,
        offset: int,
    ) -> tuple[tuple[SourceItemDeduplicationDecision, ...], int]:
        """Return decision history for one exact source-item version."""
        ...


__all__ = ["SourceItemDeduplicationDecisionRepository"]
