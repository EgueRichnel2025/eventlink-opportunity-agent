"""Result contracts for the approved source-publication catalog."""

from dataclasses import dataclass

from opportunity_agent.domain.source_items.entities.source_item import SourceItem


@dataclass(frozen=True, slots=True)
class ListSourceItemsResult:
    """One page of source publications approved for redistribution."""

    items: tuple[SourceItem, ...]
    limit: int
    offset: int
    has_more: bool


__all__ = ["ListSourceItemsResult"]
