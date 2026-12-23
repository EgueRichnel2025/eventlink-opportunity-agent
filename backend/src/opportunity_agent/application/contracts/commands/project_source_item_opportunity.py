"""Command for projecting one source publication into the canonical catalog."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.source_items.entities.source_item import SourceItem


@dataclass(frozen=True, slots=True)
class ProjectSourceItemOpportunityCommand:
    """Project one exact source-item version using its persisted assertion batch."""

    source_item: SourceItem
    projected_at: datetime | None = None
