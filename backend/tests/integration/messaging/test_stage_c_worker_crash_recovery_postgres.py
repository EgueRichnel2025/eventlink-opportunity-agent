"""Crash/restart integration test for unacknowledged Stage C deliveries."""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from tests.integration.messaging.test_stage_c_dramatiq_worker_postgres import (
    _BACKEND_ROOT,
    _BOOTSTRAP_MODULE,
    _read_attempt_count,
    _remove_file,
    _seed_profile,
    _seed_source,
    _table_counts,
)

import opportunity_agent.messaging.worker  # noqa: F401
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.messaging.actors import discover_source_items
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)


@pytest.mark.asyncio
async def test_scholarship_stage_c_redelivers_after_abrupt_worker_death() -> None:
    """Redeliver after committed Stage C work and before the cursor is advanced."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    broker_url = os.environ.get("RABBITMQ_URL")
    if not database_url or not broker_url:
        pytest.skip("Set the dedicated PostgreSQL test URL and RabbitMQ vhost URL.")

    db_url = make_url(database_url)
    broker_parts = urlsplit(broker_url)
    if db_url.database != "eventlink_stage_c_test":
        pytest.fail("This test may use only eventlink_stage_c_test.")
    if unquote(broker_parts.path.lstrip("/")) != "stage_c_test":
        pytest.fail("This test may use only RabbitMQ vhost stage_c_test.")
    if db_url.drivername == "postgresql":
        db_url = db_url.set(drivername="postgresql+psycopg")
    engine = create_postgres_async_engine(db_url)
    session_factory = create_async_session_factory(engine)

    worker: asyncio.subprocess.Process | None = None
    attempt_fd, attempt_name = tempfile.mkstemp(prefix="stage-c-crash-attempt-")
    marker_fd, marker_name = tempfile.mkstemp(prefix="stage-c-crash-marker-")
    os.close(attempt_fd)
    os.close(marker_fd)
    attempt_file = Path(attempt_name)
    marker_file = Path(marker_name)
    await asyncio.to_thread(_remove_file, marker_file)

    async def start_worker(source_id, *, pause: bool):
        env = os.environ.copy()
        env.update(
            {
                "EVENTLINK_DATABASE_URL": database_url,
                "VALIDATION_ENGINE_ENFORCED_CATEGORIES": "scholarship",
                "VALIDATION_ENGINE_CONTEXT_KEY": "general",
                "STAGE_C_TEST_SOURCE_ID": str(source_id),
                "STAGE_C_TEST_ATTEMPT_FILE": str(attempt_file),
                "STAGE_C_TEST_PAUSE_AFTER_PIPELINE": "1" if pause else "0",
                "STAGE_C_TEST_PAUSE_MARKER_FILE": str(marker_file),
                "PYTHONPATH": os.pathsep.join(
                    filter(
                        None,
                        (
                            str(_BACKEND_ROOT / "src"),
                            str(_BACKEND_ROOT),
                            env.get("PYTHONPATH", ""),
                        ),
                    )
                ),
            }
        )
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "dramatiq",
            "--processes",
            "1",
            "--threads",
            "1",
            f"--path={_BACKEND_ROOT}",
            "--queues=source-connectors",
            "opportunity_agent.messaging.worker",
            _BOOTSTRAP_MODULE,
            cwd=_BACKEND_ROOT,
            env=env,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
            start_new_session=True,
        )
        await asyncio.sleep(1)
        assert process.returncode is None, "Isolated worker exited during startup."
        return process

    try:
        async with engine.begin() as connection:
            rows = await connection.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname='public' AND tablename <> 'alembic_version'"
                )
            )
            tables = [row[0] for row in rows.fetchall()]
            if tables:
                quoted = ", ".join('"' + name.replace('"', '""') + '"' for name in tables)
                await connection.execute(text(f"TRUNCATE TABLE {quoted} CASCADE"))

        await _seed_profile(session_factory)
        source_id = new_entity_id()
        await _seed_source(
            session_factory,
            source_id=source_id,
            source_name="Controlled Dramatiq hard-crash test source",
            include_title_authority=True,
        )

        worker = await start_worker(source_id, pause=True)
        discover_source_items.send(
            source_id=str(source_id),
            purpose="opportunity_discovery",
            limit=10,
            job_id=str(new_entity_id()),
            keyword="scholarship",
        )

        deadline = asyncio.get_running_loop().time() + 30
        while asyncio.get_running_loop().time() < deadline and not await asyncio.to_thread(
            marker_file.exists
        ):
            assert worker.returncode is None, "Worker exited before the controlled crash point."
            await asyncio.sleep(0.1)
        assert await asyncio.to_thread(marker_file.exists), (
            "Pipeline did not reach the pre-cursor crash point."
        )
        assert await asyncio.to_thread(_read_attempt_count, attempt_file) == 1
        assert await _table_counts(engine) == {
            "source_items": 1,
            "source_item_observations": 1,
            "source_field_assessments": 13,
            "source_item_validation_assessments": 1,
            "source_item_deduplication_decisions": 1,
            "canonical_opportunities": 1,
            "source_discovery_cursors": 0,
        }

        # Terminate the complete isolated worker process group while its delivery is unacked.
        os.killpg(worker.pid, signal.SIGKILL)
        await asyncio.wait_for(worker.wait(), timeout=5)
        worker = None

        # A new consumer must receive the same broker message and complete the cursor write.
        worker = await start_worker(source_id, pause=False)
        deadline = asyncio.get_running_loop().time() + 30
        attempts = 0
        final_counts: dict[str, int] = {}
        while asyncio.get_running_loop().time() < deadline:
            attempts = await asyncio.to_thread(_read_attempt_count, attempt_file)
            final_counts = await _table_counts(engine)
            if attempts >= 2 and final_counts["source_discovery_cursors"] == 1:
                break
            assert worker.returncode is None, "Restarted worker exited during redelivery."
            await asyncio.sleep(0.25)

        assert attempts == 2, f"Expected one broker redelivery; observed {attempts} deliveries."
        assert final_counts == {
            "source_items": 1,
            "source_item_observations": 2,
            "source_field_assessments": 13,
            "source_item_validation_assessments": 1,
            "source_item_deduplication_decisions": 1,
            "canonical_opportunities": 1,
            "source_discovery_cursors": 1,
        }
        async with engine.connect() as connection:
            validation = (
                await connection.execute(
                    text(
                        "SELECT status, validation_profile_version, validation_profile_revision "
                        "FROM source_item_validation_assessments"
                    )
                )
            ).one()
            decision = (
                await connection.execute(
                    text("SELECT outcome FROM source_item_deduplication_decisions")
                )
            ).scalar_one()
            cursor = (
                await connection.execute(
                    text(
                        "SELECT next_start_record_num, total_results FROM source_discovery_cursors"
                    )
                )
            ).one()
            canonical_version = (
                await connection.execute(
                    text("SELECT current_version FROM canonical_opportunities")
                )
            ).scalar_one()

        assert validation.status == "ACCEPTED_FOR_DEDUPLICATION"
        assert validation.validation_profile_version == "scholarship-general-v1"
        assert validation.validation_profile_revision == 3
        assert decision == "CREATE_NEW"
        assert cursor.next_start_record_num == 0
        assert cursor.total_results == 1
        assert canonical_version == 1

    finally:
        if worker is not None and worker.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(worker.pid, signal.SIGTERM)
            try:
                await asyncio.wait_for(worker.wait(), timeout=5)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(worker.pid, signal.SIGKILL)
                await worker.wait()
        await asyncio.to_thread(_remove_file, attempt_file)
        await asyncio.to_thread(_remove_file, marker_file)
        await engine.dispose()
