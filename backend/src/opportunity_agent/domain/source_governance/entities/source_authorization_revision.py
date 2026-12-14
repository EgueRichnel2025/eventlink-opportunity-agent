"""Immutable, auditable version of one source authorization decision."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)


def _require_aware(value: datetime, field: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject(f"{field} must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class SourceAuthorizationRevision:
    """One immutable governance snapshot and the audit evidence for its decision."""

    authorization: SourceAuthorization
    version: int
    recorded_at: datetime
    decided_by: str
    change_reason: str

    def __post_init__(self) -> None:
        if type(self.version) is not int or self.version < 1:
            raise InvalidValueObject("Authorization revision version must be a positive integer.")
        _require_aware(self.recorded_at, "recorded_at")
        decided_by = self.decided_by.strip()
        reason = self.change_reason.strip()
        if not decided_by:
            raise InvalidValueObject("Authorization decision actor must not be blank.")
        if not reason:
            raise InvalidValueObject("Authorization change reason must not be blank.")
        object.__setattr__(self, "decided_by", decided_by)
        object.__setattr__(self, "change_reason", reason)
