"""Input contract for persisting an already normalized source publication."""

from dataclasses import dataclass

from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
)
from opportunity_agent.domain.source_items.entities.source_item import SourceItem


@dataclass(frozen=True, slots=True)
class PersistNormalizedSourceItemCommand:
    """Request to persist one normalized acquisition under a reviewed storage scope."""

    source_item: SourceItem
    source_authorization: SourceAuthorization | None
    access_method: SourceAccessMethod
    purpose: str
