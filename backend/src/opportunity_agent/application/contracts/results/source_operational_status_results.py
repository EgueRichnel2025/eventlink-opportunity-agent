"""Results for persisted source operational observations."""

from dataclasses import dataclass

from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
)


@dataclass(frozen=True, slots=True)
class RecordSourceOperationalStatusResult:
    """The committed latest operational state."""

    state: SourceOperationalState
