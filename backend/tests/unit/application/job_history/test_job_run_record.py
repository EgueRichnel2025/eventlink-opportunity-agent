"""Tests for the current Job History summary contract."""

from datetime import UTC, datetime
from uuid import uuid7

import pytest

from opportunity_agent.application.contracts.job_history import JobRunRecord, JobStatus
from opportunity_agent.domain.shared.identifiers import EntityId


def make_record(**overrides: object) -> JobRunRecord:
    now = datetime.now(UTC)
    values: dict[str, object] = {
        "job_id": EntityId(uuid7()),
        "job_type": "source_discovery",
        "trigger_type": "scheduler",
        "status": JobStatus.RUNNING,
        "component": "source-connector-worker",
        "operation": "discover",
        "source_id": None,
        "parent_job_id": None,
        "correlation_id": None,
        "trace_id": None,
        "attempt_count": 1,
        "last_event_sequence": 1,
        "last_error_code": None,
        "last_error_category": None,
        "result_summary": None,
        "created_at": now,
        "started_at": now,
        "finished_at": None,
        "updated_at": now,
    }
    values.update(overrides)
    return JobRunRecord(**values)  # type: ignore[arg-type]


def test_job_run_record_accepts_valid_running_snapshot() -> None:
    record = make_record()

    assert record.status is JobStatus.RUNNING
    assert record.attempt_count == 1
    assert record.finished_at is None


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("attempt_count", -1, "counters"),
        ("last_event_sequence", 0, "counters"),
        ("created_at", datetime(2026, 12, 30), "created_at"),
        ("started_at", datetime(2026, 12, 30), "started_at"),
        ("finished_at", datetime(2026, 12, 30), "finished_at"),
    ],
)
def test_job_run_record_rejects_invalid_counters_or_timestamps(
    field: str, value: object, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        make_record(**{field: value})
