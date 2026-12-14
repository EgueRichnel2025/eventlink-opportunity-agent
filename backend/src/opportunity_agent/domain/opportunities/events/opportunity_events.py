"""Immutable domain facts emitted after canonical opportunity mutations."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.opportunities.value_objects.opportunity_status import (
    OpportunityStatus,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId


def _require_aware(value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject("Domain event timestamp must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class OpportunityCreated:
    """A new canonical opportunity was created from source evidence."""

    opportunity_id: EntityId
    initial_version: OpportunityVersion
    occurred_at: datetime

    def __post_init__(self) -> None:
        _require_aware(self.occurred_at)
        if self.initial_version != OpportunityVersion(1):
            raise InvariantViolation(
                "OPPORTUNITY_CREATED_VERSION_INVALID",
                "An opportunity creation event must reference its initial version.",
            )


@dataclass(frozen=True, slots=True)
class OpportunityStatusChanged:
    """A canonical opportunity transitioned between lifecycle states."""

    opportunity_id: EntityId
    previous_status: OpportunityStatus
    new_status: OpportunityStatus
    version: OpportunityVersion
    occurred_at: datetime
    evidence_reference: str | None = None

    def __post_init__(self) -> None:
        _require_aware(self.occurred_at)
        if self.previous_status is self.new_status:
            raise InvariantViolation(
                "OPPORTUNITY_STATUS_EVENT_NO_CHANGE",
                "A status-changed event must describe an actual status transition.",
            )
        if self.version.value < 2:
            raise InvariantViolation(
                "OPPORTUNITY_STATUS_EVENT_VERSION_INVALID",
                "A status transition must reference a version after the initial one.",
            )
        if self.evidence_reference is not None:
            reference = self.evidence_reference.strip()
            object.__setattr__(self, "evidence_reference", reference or None)
