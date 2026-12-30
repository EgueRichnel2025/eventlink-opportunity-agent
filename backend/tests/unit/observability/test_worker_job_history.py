"""Tests for best-effort Dramatiq job-history lifecycle instrumentation."""

from importlib import import_module
from uuid import uuid4

import pytest

from opportunity_agent.application.contracts.job_history import JobEventType, JobStatus
from opportunity_agent.configuration import MessagingSettings
from opportunity_agent.messaging.rabbitmq import configure_rabbitmq_broker


@pytest.fixture(scope="module")
def actors_module():
    """Install a non-contacted broker before importing actor declarations."""
    configure_rabbitmq_broker(
        MessagingSettings(url="amqp://worker:placeholder@rabbit.example.test:5672/eventlink")
    )
    return import_module("opportunity_agent.messaging.actors")


def _run_job(actors_module, *, task, events):
    return actors_module._run_tracked_job(
        job_id=str(uuid4()),
        job_type="source_discovery",
        operation="discover",
        source_id=str(uuid4()),
        task=task,
    )


def test_tracked_worker_job_records_start_and_success_with_safe_counters(
    actors_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    events: list[dict[str, object]] = []
    monkeypatch.setattr(actors_module, "_record_job_event", lambda **kwargs: events.append(kwargs))
    result = {"status": "completed", "discovered": 4, "persisted": {"created": 2, "updated": 1}}

    received = _run_job(actors_module, task=lambda: result, events=events)

    assert received is result
    assert [event["event_type"] for event in events] == [
        JobEventType.STARTED,
        JobEventType.SUCCEEDED,
    ]
    assert [event["status"] for event in events] == [JobStatus.RUNNING, JobStatus.SUCCEEDED]
    assert events[1]["details"] == {"discovered": 4, "persisted_total": 3}
    assert events[1]["duration_ms"] >= 0


def test_expected_governance_denial_is_not_classified_as_a_technical_failure(
    actors_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    events: list[dict[str, object]] = []
    monkeypatch.setattr(actors_module, "_record_job_event", lambda **kwargs: events.append(kwargs))

    _run_job(
        actors_module,
        task=lambda: {"status": "denied", "reason": "SOURCE_GOVERNANCE_NOT_APPROVED"},
        events=events,
    )

    terminal = events[-1]
    assert terminal["event_type"] is JobEventType.WARNING
    assert terminal["status"] is JobStatus.CANCELLED
    assert terminal["error_category"] == "governance"
    assert terminal["error_code"] == "SOURCE_GOVERNANCE_NOT_APPROVED"


def test_unexpected_worker_exception_is_recorded_then_rethrown_for_dramatiq_retry(
    actors_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    events: list[dict[str, object]] = []
    monkeypatch.setattr(actors_module, "_record_job_event", lambda **kwargs: events.append(kwargs))

    def fail() -> dict[str, object]:
        raise RuntimeError("sensitive internal detail must not be persisted")

    with pytest.raises(RuntimeError, match="sensitive internal detail"):
        _run_job(actors_module, task=fail, events=events)

    assert [event["event_type"] for event in events] == [
        JobEventType.STARTED,
        JobEventType.FAILED,
    ]
    assert events[-1]["status"] is JobStatus.FAILED
    assert events[-1]["error_code"] == "UNEXPECTED_WORKER_ERROR"
    assert "details" not in events[-1]


def test_monitoring_storage_failure_does_not_fail_the_business_worker(
    actors_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail_persistence(event) -> None:
        raise RuntimeError("database diagnostic with credentials must not be copied")

    monkeypatch.setattr(actors_module, "_persist_job_event", fail_persistence)

    actors_module._record_job_event(
        job_id=actors_module.new_entity_id(),
        job_type="source_health_check",
        event_type=JobEventType.STARTED,
        status=JobStatus.RUNNING,
        occurred_at=__import__("datetime").datetime.now(__import__("datetime").UTC),
        component="dramatiq-worker",
        operation="health",
    )


def test_synchronous_monitoring_write_is_skipped_inside_an_active_event_loop(
    actors_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[object] = []
    monkeypatch.setattr(actors_module, "_persist_job_event", lambda event: calls.append(event))

    async def emit() -> None:
        actors_module._record_job_event(
            job_id=actors_module.new_entity_id(),
            job_type="source_health_check",
            event_type=JobEventType.STARTED,
            status=JobStatus.RUNNING,
            occurred_at=__import__("datetime").datetime.now(__import__("datetime").UTC),
            component="dramatiq-worker",
            operation="health",
        )

    import asyncio

    asyncio.run(emit())
    assert calls == []
