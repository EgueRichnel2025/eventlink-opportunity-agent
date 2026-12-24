"""Application-owned contracts for external integration adapters."""

from .official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcherPort,
    OfficialPageSnapshot,
)

__all__ = ["OfficialOpportunityPageFetcherPort", "OfficialPageSnapshot"]
