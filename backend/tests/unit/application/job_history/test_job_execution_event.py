"""Tests for the versioned and privacy-conscious Job History event contract."""

from datetime import UTC, datetime
from uuid import uuid7

import pytest

from opportunity_agent.application.contracts.job_history import (
    JobEventType,
    JobExecutionEvent,
    JobStatus,
)
from opportunity_agent.domain.shared.identifiers import EntityId


def make_event(**overrides: object) -> JobExecutionEvent:
    values: dict[str, object] = {
        "event_id": EntityId(uuid7()),
        "job_id": EntityId(uuid7()),
        "job_type": "source_discovery",
        "event_type": JobEventType.STARTED,
        "occurred_at": datetime.now(UTC),
        "component": "source-connector-worker",
        "operation": "discover",
        "status": JobStatus.RUNNING,
    }
    values.update(overrides)
    return JobExecutionEvent(**values)  # type: ignore[arg-type]


def test_job_event_accepts_timezone_aware_minimized_metadata() -> None:
    details = {"batch_size": 12, "source_count": 2}
    event = make_event(details=details, duration_ms=250, trace_id="a" * 32)

    details["batch_size"] = 500

    assert event.details == {"batch_size": 12, "source_count": 2}
    assert event.schema_version == 1


def test_job_event_rejects_naive_timestamp() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        make_event(occurred_at=datetime(2026, 12, 30))


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("component", "  ", "component"),
        ("operation", "x" * 121, "operation"),
        ("duration_ms", -1, "duration_ms"),
        ("duration_ms", True, "duration_ms"),
        ("sequence", 0, "sequence"),
        ("schema_version", 2, "schema version"),
        ("details", [], "JSON object"),
        ("details", {str(index): index for index in range(33)}, "32 top-level"),
        ("details", {"access_token": "never persist"}, "sensitive"),
        ("details", {"payload": ["full body"]}, "scalar"),
    ],
)
def test_job_event_rejects_invalid_or_unbounded_values(
    field: str, value: object, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        make_event(**{field: value})


def test_job_statuses_keep_business_decisions_separate_from_execution_status() -> None:
    assert JobStatus.FAILED.value == "failed"
    assert JobStatus.PARTIALLY_SUCCEEDED.value == "partially_succeeded"
    assert JobEventType.WARNING.value == "warning"
    assert JobEventType.RETRY_SCHEDULED.value == "retry_scheduled"
