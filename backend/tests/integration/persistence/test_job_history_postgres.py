"""Real PostgreSQL coverage for ordered, idempotent Job History event persistence."""

from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import os
import stat
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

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
from opportunity_agent.maintenance.job_history_archive import (
    archive_job_history,
    verify_job_history_archive,
)
from opportunity_agent.maintenance.job_history_purge import purge_job_history_archive
from opportunity_agent.maintenance.job_history_restore import restore_job_history_archive
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.models.job_history import JobRunModel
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


@pytest.mark.asyncio
async def test_job_history_archive_is_integrity_checked_idempotent_and_non_destructive(
    tmp_path: Path,
) -> None:
    """Archive old terminal jobs without deleting the original append-only history."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set EVENTLINK_TEST_DATABASE_URL to a dedicated PostgreSQL test database.")
    await _upgrade_test_schema(database_url)
    url = make_url(database_url)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    engine = create_postgres_async_engine(url)
    session_factory = create_async_session_factory(engine)
    now = datetime.now(UTC)
    finished_values = (now - timedelta(days=2_000), now - timedelta(days=1_900))
    job_ids = (new_entity_id(), new_entity_id())
    job_type = f"archive_test_{new_entity_id()}"

    try:
        for index, (job_id, finished) in enumerate(zip(job_ids, finished_values, strict=True)):
            queued = replace(
                _event(
                    job_id=job_id,
                    event_type=JobEventType.QUEUED,
                    status=JobStatus.QUEUED,
                    occurred_at=finished - timedelta(seconds=2),
                ),
                job_type=job_type,
            )
            started = replace(
                _event(
                    job_id=job_id,
                    event_type=JobEventType.STARTED,
                    status=JobStatus.RUNNING,
                    occurred_at=finished - timedelta(seconds=1),
                ),
                trigger="rabbitmq",
                job_type=job_type,
            )
            succeeded = replace(
                _event(
                    job_id=job_id,
                    event_type=JobEventType.SUCCEEDED,
                    status=JobStatus.SUCCEEDED,
                    occurred_at=finished,
                    details={"archived_test_job": index + 1},
                ),
                trigger="rabbitmq",
                job_type=job_type,
            )
            for event in (queued, started, succeeded):
                async with session_factory() as session, session.begin():
                    await SqlAlchemyJobHistoryRepository(session).append(event)

        cutoff = now - timedelta(days=90)
        first = await archive_job_history(
            session_factory=session_factory,
            cutoff=cutoff,
            output_dir=tmp_path,
            limit=1,
            job_type=job_type,
        )
        assert first["created"] is True
        assert first["archive_dir"] is not None
        assert first["job_count"] == 1
        first_dir = Path(str(first["archive_dir"]))
        first_file = first_dir / "records.jsonl.gz"
        first_manifest = json.loads((first_dir / "manifest.json").read_text(encoding="utf-8"))
        verified_first = verify_job_history_archive(first_dir)
        assert verified_first["job_count"] == 1
        assert verified_first["event_count"] == first["event_count"]
        assert (
            hashlib.sha256(first_file.read_bytes()).hexdigest() == first_manifest["archive_sha256"]
        )
        assert first_manifest["job_count"] == first["job_count"]
        assert first_manifest["event_count"] == first["event_count"]
        assert stat.S_IMODE(first_file.stat().st_mode) == 0o600

        with gzip.open(first_file, "rt", encoding="utf-8") as source:
            first_records = [json.loads(line) for line in source]
        first_job_ids = {
            record["record"]["job_id"]
            for record in first_records
            if record["record_type"] == "job_run"
        }
        assert len(first_job_ids) == 1
        assert first_job_ids.issubset({str(job_id) for job_id in job_ids})

        cursor = first["next_cursor"]
        assert isinstance(cursor, dict)
        second = await archive_job_history(
            session_factory=session_factory,
            cutoff=cutoff,
            output_dir=tmp_path,
            limit=5_000,
            after_finished_at=datetime.fromisoformat(str(cursor["finished_at"])),
            after_job_id=UUID(str(cursor["job_id"])),
            job_type=job_type,
        )
        assert second["created"] is True
        assert second["archive_dir"] is not None
        second_dir = Path(str(second["archive_dir"]))
        second_file = second_dir / "records.jsonl.gz"
        second_manifest = json.loads((second_dir / "manifest.json").read_text(encoding="utf-8"))
        assert (
            hashlib.sha256(second_file.read_bytes()).hexdigest()
            == second_manifest["archive_sha256"]
        )
        with gzip.open(second_file, "rt", encoding="utf-8") as source:
            second_records = [json.loads(line) for line in source]
        second_job_ids = {
            record["record"]["job_id"]
            for record in second_records
            if record["record_type"] == "job_run"
        }
        assert len(second_job_ids) >= 1
        assert first_job_ids.isdisjoint(second_job_ids)
        assert str(job_ids[1]) in second_job_ids

        # Re-running the first bounded page verifies and reuses its existing bundle.
        repeated_first = await archive_job_history(
            session_factory=session_factory,
            cutoff=cutoff,
            output_dir=tmp_path,
            limit=1,
            job_type=job_type,
        )
        assert repeated_first["created"] is False
        assert repeated_first["archive_dir"] == first["archive_dir"]

        # A modified existing bundle must fail closed instead of being silently reused.
        first_file.write_bytes(first_file.read_bytes() + b"tampered")
        with pytest.raises(RuntimeError, match="integrity verification"):
            verify_job_history_archive(first_dir)
        with pytest.raises(RuntimeError, match="integrity verification"):
            await archive_job_history(
                session_factory=session_factory,
                cutoff=cutoff,
                output_dir=tmp_path,
                limit=1,
                job_type=job_type,
            )

        # The source rows remain queryable; archive creation is strictly copy-only.
        async with session_factory() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            for job_id in job_ids:
                run = await repository.get_run(job_id)
                assert run is not None
                assert len(await repository.list_events(job_id, limit=10, offset=0)) == 3
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_job_history_archive_restores_additively_to_dedicated_database(
    tmp_path: Path,
) -> None:
    """Restore an archive into a separately named test database without updating rows."""
    source_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    restore_url = os.environ.get("EVENTLINK_RESTORE_TEST_DATABASE_URL")
    if not source_url or not restore_url:
        pytest.skip(
            "Set EVENTLINK_TEST_DATABASE_URL and EVENTLINK_RESTORE_TEST_DATABASE_URL "
            "for the isolated archive restore drill."
        )
    restore_database = make_url(restore_url)
    if restore_database.database != "eventlink_job_history_restore_test":
        pytest.fail("Archive restoration is allowed only in eventlink_job_history_restore_test.")
    await _upgrade_test_schema(source_url)
    await _upgrade_test_schema(restore_url)

    source_parsed = make_url(source_url)
    if source_parsed.drivername == "postgresql":
        source_parsed = source_parsed.set(drivername="postgresql+psycopg")
    restore_parsed = restore_database
    if restore_parsed.drivername == "postgresql":
        restore_parsed = restore_parsed.set(drivername="postgresql+psycopg")

    source_engine = create_postgres_async_engine(source_parsed)
    restore_engine = create_postgres_async_engine(restore_parsed)
    source_sessions = create_async_session_factory(source_engine)
    restore_sessions = create_async_session_factory(restore_engine)
    now = datetime.now(UTC)
    finished = now - timedelta(days=2_000)
    job_id = new_entity_id()
    job_type = f"restore_test_{new_entity_id()}"
    try:
        events = (
            replace(
                _event(
                    job_id=job_id,
                    event_type=JobEventType.QUEUED,
                    status=JobStatus.QUEUED,
                    occurred_at=finished - timedelta(seconds=2),
                ),
                job_type=job_type,
            ),
            replace(
                _event(
                    job_id=job_id,
                    event_type=JobEventType.STARTED,
                    status=JobStatus.RUNNING,
                    occurred_at=finished - timedelta(seconds=1),
                ),
                job_type=job_type,
                trigger="rabbitmq",
            ),
            replace(
                _event(
                    job_id=job_id,
                    event_type=JobEventType.SUCCEEDED,
                    status=JobStatus.SUCCEEDED,
                    occurred_at=finished,
                    details={"restore_drill": True},
                ),
                job_type=job_type,
                trigger="rabbitmq",
            ),
        )
        for event in events:
            async with source_sessions() as session, session.begin():
                await SqlAlchemyJobHistoryRepository(session).append(event)

        archive = await archive_job_history(
            session_factory=source_sessions,
            cutoff=now - timedelta(days=90),
            output_dir=tmp_path,
            limit=10,
            job_type=job_type,
        )
        assert archive["archive_dir"] is not None
        archive_dir = Path(str(archive["archive_dir"]))

        restored = await restore_job_history_archive(
            session_factory=restore_sessions,
            archive_dir=archive_dir,
        )
        assert restored["inserted_job_count"] == 1
        assert restored["inserted_event_count"] == 3
        assert restored["existing_job_count"] == 0
        assert restored["existing_event_count"] == 0

        # Restoring the same archive again must be idempotent and insert nothing.
        repeated = await restore_job_history_archive(
            session_factory=restore_sessions,
            archive_dir=archive_dir,
        )
        assert repeated["inserted_job_count"] == 0
        assert repeated["inserted_event_count"] == 0
        assert repeated["existing_job_count"] == 1
        assert repeated["existing_event_count"] == 3

        async with restore_sessions() as session, session.begin():
            repository = SqlAlchemyJobHistoryRepository(session)
            restored_run = await repository.get_run(job_id)
            restored_events = await repository.list_events(job_id, limit=10, offset=0)
            assert restored_run is not None
            assert restored_run.status is JobStatus.SUCCEEDED
            assert restored_run.last_event_sequence == 3
            assert [event.event_type for event in restored_events] == [
                JobEventType.QUEUED,
                JobEventType.STARTED,
                JobEventType.SUCCEEDED,
            ]
    finally:
        await source_engine.dispose()
        await restore_engine.dispose()


@pytest.mark.asyncio
async def test_job_history_purge_requires_archive_restore_and_writes_immutable_audit(
    tmp_path: Path,
) -> None:
    """Purge only exact source rows after an independent exact restore comparison."""
    source_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    restore_url = os.environ.get("EVENTLINK_RESTORE_TEST_DATABASE_URL")
    if not source_url or not restore_url:
        pytest.skip("Set dedicated source and restore PostgreSQL test database URLs.")
    await _upgrade_test_schema(source_url)
    await _upgrade_test_schema(restore_url)

    source_parsed = make_url(source_url)
    restore_parsed = make_url(restore_url)
    if source_parsed.drivername == "postgresql":
        source_parsed = source_parsed.set(drivername="postgresql+psycopg")
    if restore_parsed.drivername == "postgresql":
        restore_parsed = restore_parsed.set(drivername="postgresql+psycopg")
    source_engine = create_postgres_async_engine(source_parsed)
    restore_engine = create_postgres_async_engine(restore_parsed)
    source_sessions = create_async_session_factory(source_engine)
    restore_sessions = create_async_session_factory(restore_engine)
    now = datetime.now(UTC)
    finished = now - timedelta(days=2_000)
    job_id = new_entity_id()
    job_type = f"purge_test_{new_entity_id()}"

    try:
        events = (
            replace(
                _event(
                    job_id=job_id,
                    event_type=JobEventType.QUEUED,
                    status=JobStatus.QUEUED,
                    occurred_at=finished - timedelta(seconds=2),
                ),
                job_type=job_type,
            ),
            replace(
                _event(
                    job_id=job_id,
                    event_type=JobEventType.STARTED,
                    status=JobStatus.RUNNING,
                    occurred_at=finished - timedelta(seconds=1),
                ),
                job_type=job_type,
                trigger="rabbitmq",
            ),
            replace(
                _event(
                    job_id=job_id,
                    event_type=JobEventType.SUCCEEDED,
                    status=JobStatus.SUCCEEDED,
                    occurred_at=finished,
                ),
                job_type=job_type,
                trigger="rabbitmq",
            ),
        )
        for event in events:
            async with source_sessions() as session, session.begin():
                await SqlAlchemyJobHistoryRepository(session).append(event)

        archive = await archive_job_history(
            session_factory=source_sessions,
            cutoff=now - timedelta(days=90),
            output_dir=tmp_path,
            limit=10,
            job_type=job_type,
        )
        assert archive["archive_dir"] is not None
        archive_dir = Path(str(archive["archive_dir"]))
        restored = await restore_job_history_archive(
            session_factory=restore_sessions,
            archive_dir=archive_dir,
        )
        assert restored["inserted_job_count"] == 1
        assert restored["inserted_event_count"] == 3

        # Direct DELETE attempts are rejected even when issued outside the purge function.
        with pytest.raises(DBAPIError, match="audited purge function"):
            async with source_sessions() as session, session.begin():
                await session.execute(
                    text("DELETE FROM public.job_runs WHERE job_id = :job_id"),
                    {"job_id": job_id},
                )
        with pytest.raises(DBAPIError, match="append-only"):
            async with source_sessions() as session, session.begin():
                await session.execute(
                    text("DELETE FROM public.job_execution_events WHERE job_id = :job_id"),
                    {"job_id": job_id},
                )

        purged = await purge_job_history_archive(
            source_session_factory=source_sessions,
            restore_session_factory=restore_sessions,
            archive_dir=archive_dir,
            operator_label="integration-test",
            restore_database_name=restore_parsed.database or "",
        )
        assert purged["purged_job_count"] == 1
        assert purged["purged_event_count"] == 3

        async with source_sessions() as session, session.begin():
            run = await session.get(JobRunModel, job_id)
            assert run is None
            audit_count = await session.scalar(
                text(
                    "SELECT count(*) FROM public.job_history_purge_batches "
                    "WHERE purge_batch_id = :batch_id"
                ),
                {"batch_id": UUID(str(purged["purge_batch_id"]))},
            )
            assert audit_count == 1
            with pytest.raises(DBAPIError, match="append-only"):
                await session.execute(
                    text(
                        "UPDATE public.job_history_purge_batches "
                        "SET operator_label = 'tampered' WHERE purge_batch_id = :batch_id"
                    ),
                    {"batch_id": UUID(str(purged["purge_batch_id"]))},
                )
        with pytest.raises(DBAPIError, match="append-only"):
            async with source_sessions() as session, session.begin():
                await session.execute(
                    text(
                        "DELETE FROM public.job_history_purge_batches "
                        "WHERE purge_batch_id = :batch_id"
                    ),
                    {"batch_id": UUID(str(purged["purge_batch_id"]))},
                )
    finally:
        await source_engine.dispose()
        await restore_engine.dispose()
