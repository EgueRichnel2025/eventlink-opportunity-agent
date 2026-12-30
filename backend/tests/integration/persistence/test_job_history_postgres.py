"""Real PostgreSQL coverage for ordered, idempotent Job History event persistence."""

from __future__ import annotations

import asyncio
import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command as alembic_command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from opportunity_agent.application.contracts.job_history import (
    JobEventType,
    JobExecutionEvent,
    JobStatus,
)
from opportunity_agent.application.ports.repositories.errors import RepositoryIdempotencyConflict
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.repositories.job_history import (
    SqlAlchemyJobHistoryRepository,
)

BACKEND_ROOT = Path(__file__).resolve().parents[3]


async def _upgrade_test_schema(database_url: str) -> None:
    """Upgrade only the explicitly configured dedicated test database."""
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

    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "migrations"))
    serialized_url = url.render_as_string(hide_password=False)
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


def _event(
    *,
    job_id,
    event_type: JobEventType,
    status: JobStatus,
    occurred_at: datetime,
    details: dict[str, str | int | bool | None] | None = None,
) -> JobExecutionEvent:
    return JobExecutionEvent(
        event_id=new_entity_id(),
        job_id=job_id,
        job_type="source_discovery",
        event_type=event_type,
        occurred_at=occurred_at,
        component="source-connector-worker",
        operation="discover",
        status=status,
        trigger="scheduler",
        correlation_id="correlation-job-history-test",
        trace_id="1" * 32,
        details=details or {},
    )


@pytest.mark.asyncio
async def test_job_history_is_durable_idempotent_ordered_and_concurrency_safe() -> None:
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL database ending in _test."
        )
    await _upgrade_test_schema(database_url)
    url = make_url(database_url)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    engine = create_postgres_async_engine(url)
    session_factory = create_async_session_factory(engine)
    now = datetime.now(UTC)
    job_id = new_entity_id()
    queued = _event(
        job_id=job_id,
        event_type=JobEventType.QUEUED,
        status=JobStatus.QUEUED,
        occurred_at=now,
    )
    started = replace(
        _event(
            job_id=job_id,
            event_type=JobEventType.STARTED,
            status=JobStatus.RUNNING,
            occurred_at=now + timedelta(seconds=1),
        ),
        trigger="rabbitmq",
    )
    succeeded = replace(
        _event(
            job_id=job_id,
            event_type=JobEventType.SUCCEEDED,
            status=JobStatus.SUCCEEDED,
            occurred_at=now + timedelta(seconds=3),
            details={"discovered": 12, "persisted": 8},
        ),
        trigger="rabbitmq",
    )
    try:
        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            assert await repository.append(queued) is True
        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            assert await repository.append(started) is True
        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            assert await repository.append(succeeded) is True
        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            assert await repository.append(succeeded) is False

        with pytest.raises(RepositoryIdempotencyConflict):
            async with session_factory() as session, session.begin():
                repository = SqlAlchemyJobHistoryRepository(session)
                await repository.append(replace(succeeded, status=JobStatus.FAILED))

        with pytest.raises(DBAPIError, match="job execution events are append-only"):
            async with session_factory() as session, session.begin():
                await session.execute(
                    text(
                        "UPDATE job_execution_events SET status = 'failed' "
                        "WHERE event_id = :event_id"
                    ),
                    {"event_id": str(succeeded.event_id)},
                )
        with pytest.raises(DBAPIError, match="job execution events are append-only"):
            async with session_factory() as session, session.begin():
                await session.execute(
                    text("DELETE FROM job_execution_events WHERE event_id = :event_id"),
                    {"event_id": str(succeeded.event_id)},
                )

        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            run = await repository.get_run(job_id)
            assert run is not None
            assert run.status is JobStatus.SUCCEEDED
            assert run.trigger_type == "scheduler"
            assert run.attempt_count == 1
            assert run.last_event_sequence == 3
            assert run.created_at == now
            assert run.started_at == now + timedelta(seconds=1)
            assert run.finished_at == now + timedelta(seconds=3)
            assert run.result_summary == {"discovered": 12, "persisted": 8}

            events = await repository.list_events(job_id, limit=20, offset=0)
            assert [item.event_type for item in events] == [
                JobEventType.QUEUED,
                JobEventType.STARTED,
                JobEventType.SUCCEEDED,
            ]
            assert events[0].trigger == "scheduler"
            assert events[1].trigger == "rabbitmq"
            assert events[2].trigger == "rabbitmq"
            assert [item.event_id for item in events] == [
                queued.event_id,
                started.event_id,
                succeeded.event_id,
            ]
            assert events[-1].details == {"discovered": 12, "persisted": 8}
            page, total = await repository.list_runs(
                limit=10,
                offset=0,
                status=JobStatus.SUCCEEDED,
                job_type="source_discovery",
            )
            assert total >= 1
            assert any(item.job_id == job_id for item in page)

        retry_job_id = new_entity_id()
        retry_events = (
            _event(
                job_id=retry_job_id,
                event_type=JobEventType.QUEUED,
                status=JobStatus.QUEUED,
                occurred_at=now,
            ),
            _event(
                job_id=retry_job_id,
                event_type=JobEventType.STARTED,
                status=JobStatus.RUNNING,
                occurred_at=now + timedelta(seconds=1),
            ),
            replace(
                _event(
                    job_id=retry_job_id,
                    event_type=JobEventType.FAILED,
                    status=JobStatus.FAILED,
                    occurred_at=now + timedelta(seconds=2),
                ),
                error_code="SOURCE_TIMEOUT",
                error_category="transient",
            ),
            _event(
                job_id=retry_job_id,
                event_type=JobEventType.STARTED,
                status=JobStatus.RUNNING,
                occurred_at=now + timedelta(seconds=5),
            ),
            _event(
                job_id=retry_job_id,
                event_type=JobEventType.SUCCEEDED,
                status=JobStatus.SUCCEEDED,
                occurred_at=now + timedelta(seconds=8),
                details={"discovered": 3},
            ),
        )
        for retry_event in retry_events:
            async with session_factory() as session, session.begin():
                await SqlAlchemyJobHistoryRepository(session).append(retry_event)
        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            retried_run = await repository.get_run(retry_job_id)
            assert retried_run is not None
            assert retried_run.status is JobStatus.SUCCEEDED
            assert retried_run.attempt_count == 2
            assert retried_run.last_event_sequence == 5
            assert retried_run.finished_at == now + timedelta(seconds=8)
            assert retried_run.last_error_code is None
            assert retried_run.result_summary == {"discovered": 3}

        concurrent_job_id = new_entity_id()
        initial = _event(
            job_id=concurrent_job_id,
            event_type=JobEventType.QUEUED,
            status=JobStatus.QUEUED,
            occurred_at=now,
        )
        competing = (
            _event(
                job_id=concurrent_job_id,
                event_type=JobEventType.PROGRESS,
                status=JobStatus.RUNNING,
                occurred_at=now + timedelta(seconds=1),
                details={"batch": 1},
            ),
            _event(
                job_id=concurrent_job_id,
                event_type=JobEventType.WARNING,
                status=JobStatus.RUNNING,
                occurred_at=now + timedelta(seconds=2),
                details={"warning_count": 1},
            ),
        )
        async with session_factory() as session, session.begin():
            await SqlAlchemyJobHistoryRepository(session).append(initial)
        barrier = asyncio.Barrier(2)

        async def append_competing(event: JobExecutionEvent) -> None:
            async with session_factory() as session, session.begin():
                await barrier.wait()
                await SqlAlchemyJobHistoryRepository(session).append(event)

        await asyncio.gather(*(append_competing(event) for event in competing))
        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            concurrent_events = await repository.list_events(
                concurrent_job_id,
                limit=10,
                offset=0,
            )
            assert len(concurrent_events) == 3
            assert [event.sequence for event in concurrent_events] == [1, 2, 3]
            concurrent_run = await repository.get_run(concurrent_job_id)
            assert concurrent_run is not None
            assert concurrent_run.last_event_sequence == 3

        # Exercise sustained contention on one job projection, beyond a two-writer race.
        stress_job_id = new_entity_id()
        stress_initial = _event(
            job_id=stress_job_id,
            event_type=JobEventType.QUEUED,
            status=JobStatus.QUEUED,
            occurred_at=now,
        )
        async with session_factory() as session, session.begin():
            await SqlAlchemyJobHistoryRepository(session).append(stress_initial)

        stress_events = tuple(
            _event(
                job_id=stress_job_id,
                event_type=(JobEventType.PROGRESS if index % 2 == 0 else JobEventType.WARNING),
                status=JobStatus.RUNNING,
                occurred_at=now + timedelta(seconds=index + 1),
                details={"sequence_hint": index + 1},
            )
            for index in range(48)
        )

        async def append_stress_event(event: JobExecutionEvent) -> None:
            async with session_factory() as session, session.begin():
                await SqlAlchemyJobHistoryRepository(session).append(event)

        await asyncio.gather(*(append_stress_event(event) for event in stress_events))
        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            stress_history = await repository.list_events(
                stress_job_id,
                limit=100,
                offset=0,
            )
            stress_run = await repository.get_run(stress_job_id)
            assert len(stress_history) == 49
            assert [event.sequence for event in stress_history] == list(range(1, 50))
            assert stress_run is not None
            assert stress_run.last_event_sequence == 49
    finally:
        await engine.dispose()
