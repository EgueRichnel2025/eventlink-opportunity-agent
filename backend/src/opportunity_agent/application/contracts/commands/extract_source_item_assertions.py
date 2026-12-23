"""Command to analyze one already-ingested source publication version."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
)
from opportunity_agent.domain.source_items.entities.source_item import SourceItem


@dataclass(frozen=True, slots=True)
class ExtractSourceItemAssertionsCommand:
    """Request field extraction under one exact approved content-use scope."""

    source_item: SourceItem
    access_method: SourceAccessMethod
    content_type: str
    purpose: str
    extracted_at: datetime | None = None
