"""Input contract for recording a trusted connector-health observation."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)


@dataclass(frozen=True, slots=True)
class RecordSourceOperationalStatusCommand:
    """Latest status reported by an internal connector or health monitor."""

    source_id: EntityId
    operational_status: OperationalStatus
    observed_by: str
    change_reason: str
