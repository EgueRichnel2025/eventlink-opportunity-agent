"""Tests for the PostgreSQL scheduler dispatch observer's safe event mapping."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from opportunity_agent.application.contracts.job_history import JobEventType, JobStatus
from opportunity_agent.configuration import WorkerRuntimeSettings
from opportunity_agent.scheduling.job_history_dispatch_observer import (
    PostgresJobHistoryDispatchObserver,
)


def test_scheduler_observer_emits_queued_and_publish_failure_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observer = PostgresJobHistoryDispatchObserver(
        WorkerRuntimeSettings(
            database_url="postgresql+psycopg://test:test@localhost/eventlink_test"
        )
    )
    recorded = []

    async def capture_persist(event) -> None:
        recorded.append(event)

    monkeypatch.setattr(observer, "_persist", capture_persist)
    job_id = str(uuid4())
    source_id = str(uuid4())
    observer.record_queued(
        job_id=job_id,
        job_type="source_discovery",
        operation="discover",
        source_id=source_id,
    )
    observer.record_publish_failed(
        job_id=job_id,
        job_type="source_discovery",
        operation="discover",
        source_id=source_id,
    )

    assert [event.event_type for event in recorded] == [
        JobEventType.QUEUED,
        JobEventType.FAILED,
    ]
    assert [event.status for event in recorded] == [JobStatus.QUEUED, JobStatus.FAILED]
    assert {event.job_id for event in recorded} == {recorded[0].job_id}
    assert all(event.source_id is not None for event in recorded)
    assert recorded[-1].error_code == "RABBITMQ_PUBLISH_FAILED"
    assert recorded[-1].error_category == "message_delivery"
    assert all(event.component == "scheduler" for event in recorded)


def test_scheduler_observer_does_not_persist_inside_an_active_event_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observer = PostgresJobHistoryDispatchObserver(
        WorkerRuntimeSettings(
            database_url="postgresql+psycopg://test:test@localhost/eventlink_test"
        )
    )
    recorded = []

    async def capture_persist(event) -> None:
        recorded.append(event)

    monkeypatch.setattr(observer, "_persist", capture_persist)

    import asyncio

    async def emit() -> None:
        observer.record_queued(
            job_id=str(uuid4()),
            job_type="source_discovery",
            operation="discover",
            source_id=None,
        )

    asyncio.run(emit())
    assert recorded == []


def test_scheduler_observer_emits_expired_event_for_skipped_occurrence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observer = PostgresJobHistoryDispatchObserver(
        WorkerRuntimeSettings(
            database_url="postgresql+psycopg://test:test@localhost/eventlink_test"
        )
    )
    recorded = []

    async def capture_persist(event) -> None:
        recorded.append(event)

    monkeypatch.setattr(observer, "_persist", capture_persist)
    scheduled_at = datetime(2026, 12, 30, 10, 0, tzinfo=UTC)
    source_id = str(uuid4())

    observer.record_skipped(
        job_type="source_discovery",
        operation="discover",
        source_id=source_id,
        scheduled_at=scheduled_at,
        reason_code="SCHEDULER_MISFIRE",
    )

    assert len(recorded) == 1
    event = recorded[0]
    assert event.event_type is JobEventType.EXPIRED
    assert event.status is JobStatus.EXPIRED
    assert event.component == "scheduler"
    assert event.trigger == "apscheduler"
    assert str(event.source_id) == source_id
    assert event.error_code == "SCHEDULER_MISFIRE"
    assert event.error_category == "scheduler"
    assert event.details == {"scheduled_at": scheduled_at.isoformat()}
