"""Domain invariants for source operational snapshots."""

from datetime import UTC, datetime

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)


def make_state(**overrides: object) -> SourceOperationalState:
    values: dict[str, object] = {
        "source_id": new_entity_id(),
        "status": OperationalStatus.ENABLED,
        "version": 1,
        "observed_at": datetime.now(UTC),
        "observed_by": "connector-health-monitor",
        "change_reason": "Source endpoint responded successfully.",
    }
    values.update(overrides)
    return SourceOperationalState(**values)  # type: ignore[arg-type]


def test_operational_state_trims_audit_fields() -> None:
    state = make_state(observed_by="  health-monitor  ", change_reason="  Healthy.  ")
    assert state.observed_by == "health-monitor"
    assert state.change_reason == "Healthy."


@pytest.mark.parametrize("version", [0, -1])
def test_operational_state_requires_positive_version(version: int) -> None:
    with pytest.raises(InvalidValueObject, match="positive"):
        make_state(version=version)


def test_operational_state_requires_timezone_aware_observation_time() -> None:
    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        make_state(observed_at=datetime(2026, 12, 15, 10, 0))


@pytest.mark.parametrize("field,value", [("observed_by", "  "), ("change_reason", "")])
def test_operational_state_requires_audit_evidence(field: str, value: str) -> None:
    with pytest.raises(InvalidValueObject):
        make_state(**{field: value})
