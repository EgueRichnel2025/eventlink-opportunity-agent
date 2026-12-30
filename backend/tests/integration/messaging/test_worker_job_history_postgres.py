"""PostgreSQL integration for the Dramatiq worker-to-Job-History boundary."""

from __future__ import annotations

import asyncio
import importlib
import os
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command as alembic_command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.engine import make_url

from opportunity_agent.application.contracts.job_history import JobEventType, JobStatus
from opportunity_agent.configuration import MessagingSettings
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.messaging.rabbitmq import configure_rabbitmq_broker
from opportunity_agent.observability.metrics import (
    create_api_metrics,
    refresh_job_history_metrics,
)
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.models.job_history import JobRunModel
from opportunity_agent.persistence.repositories.job_history import (
    SqlAlchemyJobHistoryRepository,
)

BACKEND_ROOT = Path(__file__).resolve().parents[3]


async def _upgrade_test_schema(database_url: str) -> str:
    """Upgrade only an explicitly named dedicated test database."""
    url = make_url(database_url)
    if not url.database or not url.database.lower().endswith("_test"):
        pytest.fail(
            "EVENTLINK_TEST_DATABASE_URL must target a dedicated PostgreSQL database "
            "whose name ends in _test."
        )
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("PostgreSQL integration tests require the Psycopg 3 driver.")

    serialized_url = url.render_as_string(hide_password=False)
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", serialized_url.replace("%", "%%"))
    previous_url = os.environ.get("EVENTLINK_DATABASE_URL")
    os.environ["EVENTLINK_DATABASE_URL"] = serialized_url
    try:
        await asyncio.to_thread(alembic_command.upgrade, config, "head")
    finally:
        if previous_url is None:
            os.environ.pop("EVENTLINK_DATABASE_URL", None)
        else:
            os.environ["EVENTLINK_DATABASE_URL"] = previous_url
    return serialized_url


@pytest.mark.asyncio
async def test_dramatiq_attempt_lifecycle_is_persisted_without_payloads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )
    serialized_url = await _upgrade_test_schema(database_url)
    monkeypatch.setenv("EVENTLINK_DATABASE_URL", serialized_url)
    configure_rabbitmq_broker(
        MessagingSettings(url="amqp://worker:placeholder@rabbit.example.test:5672/eventlink")
    )
    actors_module = importlib.import_module("opportunity_agent.messaging.actors")

    job_id = new_entity_id()
    source_id = new_entity_id()
    result = await asyncio.to_thread(
        actors_module._run_tracked_job,
        job_id=str(job_id),
        job_type="source_discovery",
        operation="discover",
        source_id=str(source_id),
        task=lambda: {
            "status": "completed",
            "source_id": str(source_id),
            "discovered": 7,
            "persisted": {"created": 4, "updated": 2},
            "raw_payload": "must never enter operational history",
        },
    )
    assert result["status"] == "completed"

    failed_job_id = new_entity_id()

    def fail_worker() -> dict[str, object]:
        raise RuntimeError("private provider response must not be persisted")

    with pytest.raises(RuntimeError, match="private provider response"):
        await asyncio.to_thread(
            actors_module._run_tracked_job,
            job_id=str(failed_job_id),
            job_type="source_health_check",
            operation="health",
            source_id=None,
            task=fail_worker,
        )

    url = make_url(serialized_url)
    engine = create_postgres_async_engine(url)
    try:
        session_factory = create_async_session_factory(engine)
        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            run = await repository.get_run(job_id)
            assert run is not None
            assert run.status is JobStatus.SUCCEEDED
            assert run.attempt_count == 1
            assert run.last_event_sequence == 2
            assert run.result_summary == {"discovered": 7, "persisted_total": 6}
            assert run.source_id == source_id
            events = await repository.list_events(job_id, limit=10, offset=0)
            assert [event.event_type for event in events] == [
                JobEventType.STARTED,
                JobEventType.SUCCEEDED,
            ]
            assert all(event.occurred_at.tzinfo == UTC for event in events)

            failed_run = await repository.get_run(failed_job_id)
            assert failed_run is not None
            assert failed_run.status is JobStatus.FAILED
            assert failed_run.last_error_code == "UNEXPECTED_WORKER_ERROR"
            failed_events = await repository.list_events(failed_job_id, limit=10, offset=0)
            assert [event.event_type for event in failed_events] == [
                JobEventType.STARTED,
                JobEventType.FAILED,
            ]
            assert "raw_payload" not in str(events)
            assert "private provider response" not in str(failed_events)

        metrics = create_api_metrics()
        await refresh_job_history_metrics(engine, metrics)
        assert (
            metrics.registry.get_sample_value("opportunity_agent_job_history_database_available")
            == 1.0
        )
        assert (
            metrics.registry.get_sample_value(
                "opportunity_agent_job_runs",
                {"job_type": "source_discovery", "status": "succeeded"},
            )
            >= 1.0
        )
        assert (
            metrics.registry.get_sample_value(
                "opportunity_agent_job_attempts",
                {"job_type": "source_discovery"},
            )
            >= 1.0
        )
        assert (
            metrics.registry.get_sample_value(
                "opportunity_agent_job_execution_events",
                {"job_type": "source_discovery", "event_type": "started"},
            )
            >= 1.0
        )
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_scheduler_dispatch_observer_persists_queue_and_publish_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )
    serialized_url = await _upgrade_test_schema(database_url)
    monkeypatch.setenv("EVENTLINK_DATABASE_URL", serialized_url)
    from opportunity_agent.scheduling.job_history_dispatch_observer import (
        PostgresJobHistoryDispatchObserver,
    )

    observer = PostgresJobHistoryDispatchObserver()
    queued_job_id = str(new_entity_id())
    failed_job_id = str(new_entity_id())
    source_id = str(new_entity_id())
    await asyncio.to_thread(
        observer.record_queued,
        job_id=queued_job_id,
        job_type="source_discovery",
        operation="discover",
        source_id=source_id,
    )
    await asyncio.to_thread(
        observer.record_queued,
        job_id=failed_job_id,
        job_type="source_discovery",
        operation="discover",
        source_id=source_id,
    )
    await asyncio.to_thread(
        observer.record_publish_failed,
        job_id=failed_job_id,
        job_type="source_discovery",
        operation="discover",
        source_id=source_id,
    )
    scheduled_at = datetime.now(UTC)
    await asyncio.to_thread(
        observer.record_skipped,
        job_type="source_discovery",
        operation="discover",
        source_id=source_id,
        scheduled_at=scheduled_at,
        reason_code="SCHEDULER_MISFIRE",
    )

    engine = create_postgres_async_engine(make_url(serialized_url))
    try:
        session_factory = create_async_session_factory(engine)
        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            queued_run = await repository.get_run(EntityId(UUID(queued_job_id)))
            failed_run = await repository.get_run(EntityId(UUID(failed_job_id)))
            assert queued_run is not None
            assert queued_run.status is JobStatus.QUEUED
            assert queued_run.last_event_sequence == 1
            assert queued_run.finished_at is None
            assert failed_run is not None
            assert failed_run.status is JobStatus.FAILED
            assert failed_run.last_error_code == "RABBITMQ_PUBLISH_FAILED"
            failed_events = await repository.list_events(
                failed_run.job_id,
                limit=10,
                offset=0,
            )
            assert [event.event_type for event in failed_events] == [
                JobEventType.QUEUED,
                JobEventType.FAILED,
            ]
            expired_model = await session.scalar(
                select(JobRunModel)
                .where(
                    JobRunModel.job_type == "source_discovery",
                    JobRunModel.status == JobStatus.EXPIRED.value,
                    JobRunModel.last_error_code == "SCHEDULER_MISFIRE",
                    JobRunModel.source_id == UUID(source_id),
                )
                .order_by(JobRunModel.created_at.desc())
                .limit(1)
            )
            assert expired_model is not None
            expired_run = await repository.get_run(EntityId(expired_model.job_id))
            assert expired_run is not None
            assert expired_run.status is JobStatus.EXPIRED
            assert expired_run.last_error_category == "scheduler"
            expired_events = await repository.list_events(
                expired_run.job_id,
                limit=10,
                offset=0,
            )
            assert len(expired_events) == 1
            assert expired_events[0].event_type is JobEventType.EXPIRED
            assert expired_events[0].details == {"scheduled_at": scheduled_at.isoformat()}

        metrics = create_api_metrics()
        await refresh_job_history_metrics(engine, metrics)
        assert (
            metrics.registry.get_sample_value(
                "opportunity_agent_job_runs",
                {"job_type": "source_discovery", "status": "queued"},
            )
            >= 1.0
        )
        assert (
            metrics.registry.get_sample_value(
                "opportunity_agent_job_backlog_oldest_age_seconds",
                {"job_type": "source_discovery"},
            )
            >= 0.0
        )
    finally:
        await engine.dispose()
