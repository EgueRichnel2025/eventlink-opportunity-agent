"""Traceable acquisition provenance for a source publication observation."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    canonicalize_http_url,
)


@dataclass(frozen=True, slots=True)
class SourceProvenance:
    """The source, connector, origin URL, and execution that retrieved an item."""

    source_id: EntityId
    connector_id: str
    original_url: str
    retrieved_at: datetime
    query_id: EntityId | None = None
    job_id: EntityId | None = None

    def __post_init__(self) -> None:
        if not self.connector_id.strip():
            raise InvalidValueObject("Connector identifier must not be blank.")
        object.__setattr__(self, "connector_id", self.connector_id.strip())
        canonicalize_http_url(self.original_url)
        if self.retrieved_at.tzinfo is None or self.retrieved_at.utcoffset() is None:
            raise InvalidValueObject("Source retrieval timestamp must be timezone-aware.")
