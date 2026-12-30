"""Command to decide a validated Source Item's canonical identity before projection."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class EvaluateSourceItemDeduplicationCommand:
    """Evaluate one exact current Source Item against the canonical catalog."""

    source_item_id: EntityId
    source_item_version: int
    validation_evaluation_key: str
    evaluated_at: datetime | None = None


__all__ = ["EvaluateSourceItemDeduplicationCommand"]
