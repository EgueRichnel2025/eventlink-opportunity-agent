"""Result of one pre-canonical deduplication decision."""

from dataclasses import dataclass

from opportunity_agent.domain.matching.entities.source_item_deduplication_decision import (
    SourceItemDeduplicationDecision,
)


@dataclass(frozen=True, slots=True)
class EvaluateSourceItemDeduplicationResult:
    """Persisted decision and whether this invocation created it."""

    decision: SourceItemDeduplicationDecision
    created: bool


__all__ = ["EvaluateSourceItemDeduplicationResult"]
