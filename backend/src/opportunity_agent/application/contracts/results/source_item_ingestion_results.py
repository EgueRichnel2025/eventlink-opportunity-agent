"""Result contracts for source publication ingestion persistence."""

from dataclasses import dataclass
from enum import StrEnum

from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.entities.source_item_observation import (
    SourceItemObservation,
)


class SourceItemPersistenceDisposition(StrEnum):
    """Persistence outcome for one normalized source acquisition."""

    CREATED = "created"
    UNCHANGED = "unchanged"
    REVISED = "revised"


@dataclass(frozen=True, slots=True)
class PersistNormalizedSourceItemResult:
    """Persisted publication state and the observation for the current acquisition."""

    source_item: SourceItem
    observation: SourceItemObservation
    disposition: SourceItemPersistenceDisposition
