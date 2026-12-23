"""Stable contracts exchanged between connector adapters and application workflows."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_items.entities.source_item import SourceItem


@dataclass(frozen=True, slots=True)
class ConnectorDiscoveryRequest:
    """Bounded request to discover source publications from one configured connector."""

    query_id: EntityId | None
    job_id: EntityId | None
    limit: int = 25
    keyword: str | None = None

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Connector discovery limit must be between 1 and 100.")
        if self.keyword is not None:
            normalized = self.keyword.strip()
            if not normalized or len(normalized) > 500:
                raise ValueError("Connector keyword must contain between 1 and 500 characters.")
            object.__setattr__(self, "keyword", normalized)


@dataclass(frozen=True, slots=True)
class ConnectorHealthResult:
    """A successfully completed, governance-approved connector health check."""

    checked_at: datetime
    content_type: str
    bytes_received: int


@dataclass(frozen=True, slots=True)
class ConnectorDiscoveryResult:
    """Normalized publications and bounded transport metadata from one feed response."""

    source_id: EntityId
    retrieved_at: datetime
    content_type: str
    bytes_received: int
    items: tuple[SourceItem, ...]
