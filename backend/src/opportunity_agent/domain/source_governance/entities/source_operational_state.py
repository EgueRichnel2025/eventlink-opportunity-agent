"""Latest persisted technical observation for one registered source."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)


@dataclass(frozen=True, slots=True)
class SourceOperationalState:
    """Current connector availability with versioned observation metadata."""

    source_id: EntityId
    status: OperationalStatus
    version: int
    observed_at: datetime
    observed_by: str
    change_reason: str

    def __post_init__(self) -> None:
        if self.version < 1:
            raise InvalidValueObject("Operational state version must be positive.")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise InvalidValueObject("Operational observation time must be timezone-aware.")
        observer = self.observed_by.strip()
        reason = self.change_reason.strip()
        if not observer:
            raise InvalidValueObject("Operational state observer must not be blank.")
        if not reason:
            raise InvalidValueObject("Operational state reason must not be blank.")
        object.__setattr__(self, "observed_by", observer)
        object.__setattr__(self, "change_reason", reason)
