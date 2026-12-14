"""Input contract for persisting an already normalized source publication."""

from dataclasses import dataclass

from opportunity_agent.domain.source_items.entities.source_item import SourceItem


@dataclass(frozen=True, slots=True)
class PersistNormalizedSourceItemCommand:
    """Request to persist one normalized acquisition candidate.

    The candidate is a transient version-one value produced after upstream
    connector, security, extraction, and normalization steps have completed.
    """

    source_item: SourceItem
