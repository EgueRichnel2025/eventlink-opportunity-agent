"""Concurrent duplicate Dramatiq deliveries and discovery-cursor compare-and-swap."""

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
async def test_stage_c_handles_concurrent_duplicate_deliveries_and_cursor_race() -> None:
    """Two workers process one identical page; one cursor CAS wins without duplicate data."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    broker_url = os.environ.get("RABBITMQ_URL")
    if not database_url or not broker_url:
        pytest.skip("Set the dedicated PostgreSQL test URL and RabbitMQ vhost URL.")

    db_url = make_url(database_url)
    if db_url.database != "eventlink_stage_c_test":
        pytest.fail("This test may use only eventlink_stage_c_test.")
    if unquote(urlsplit(broker_url).path.lstrip("/")) != "stage_c_test":
        pytest.fail("This test may use only RabbitMQ vhost stage_c_test.")
    if db_url.drivername == "postgresql":
        db_url = db_url.set(drivername="postgresql+psycopg")
    engine = create_postgres_async_engine(db_url)
    session_factory = create_async_session_factory(engine)

    worker: asyncio.subprocess.Process | None = None
    attempt_fd, attempt_name = tempfile.mkstemp(prefix="stage-c-concurrent-attempt-")
    event_fd, event_name = tempfile.mkstemp(prefix="stage-c-cursor-events-")
    os.close(attempt_fd)
    os.close(event_fd)
    attempt_file = Path(attempt_name)
    event_file = Path(event_name)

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
            source_name="Controlled concurrent Stage C test source",
            include_title_authority=True,
        )

        env = os.environ.copy()
        env.update(
            {
                "EVENTLINK_DATABASE_URL": database_url,
                "VALIDATION_ENGINE_ENFORCED_CATEGORIES": "scholarship",
                "VALIDATION_ENGINE_CONTEXT_KEY": "general",
                "STAGE_C_TEST_SOURCE_ID": str(source_id),
                "STAGE_C_TEST_ATTEMPT_FILE": str(attempt_file),
                "STAGE_C_TEST_PAUSE_AFTER_PIPELINE": "0",
                "STAGE_C_TEST_PAUSE_MARKER_FILE": str(event_file),
                "STAGE_C_TEST_PAUSE_IN_TRANSACTION": "0",
                "STAGE_C_TEST_TRANSACTION_MARKER_FILE": str(event_file),
                "STAGE_C_TEST_WAIT_FOR_DELIVERIES": "2",
                "STAGE_C_TEST_VALID_PAGINATION_ALWAYS": "1",
                "STAGE_C_TEST_PAGINATION_ADVANCE": "1",
                "STAGE_C_TEST_CURSOR_EVENT_FILE": str(event_file),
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
        command = [
            sys.executable,
            "-m",
            "dramatiq",
            "--processes",
            "1",
            "--threads",
            "2",
            f"--path={_BACKEND_ROOT}",
            "--queues=source-connectors",
            "opportunity_agent.messaging.worker",
            _BOOTSTRAP_MODULE,
        ]
        worker = await asyncio.create_subprocess_exec(
            *command,
            cwd=_BACKEND_ROOT,
            env=env,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
            start_new_session=True,
        )
        await asyncio.sleep(1)
        assert worker.returncode is None, "Isolated concurrent Dramatiq worker exited at startup."

        # Exact same actor payload and job ID: this emulates duplicated broker delivery.
        job_id = str(new_entity_id())
        payload = {
            "source_id": str(source_id),
            "purpose": "opportunity_discovery",
            "limit": 10,
            "job_id": job_id,
            "keyword": "scholarship",
        }
        discover_source_items.send(**payload)
        discover_source_items.send(**payload)

        deadline = asyncio.get_running_loop().time() + 45
        events: list[str] = []
        attempts = 0
        final_counts: dict[str, int] = {}
        while asyncio.get_running_loop().time() < deadline:
            attempts = await asyncio.to_thread(_read_attempt_count, attempt_file)
            events = (await asyncio.to_thread(event_file.read_text)).splitlines()
            final_counts = await _table_counts(engine)
            if attempts >= 2 and len(events) >= 2 and final_counts["source_discovery_cursors"] == 1:
                break
            assert worker.returncode is None, "Concurrent Stage C worker exited during processing."
            await asyncio.sleep(0.25)

        assert attempts == 2, f"Expected exactly two concurrent deliveries, received {attempts}."
        assert sorted(events) == ["advanced", "conflict"], (
            "Expected one cursor compare-and-swap winner and one stale-page conflict; "
            f"observed events={events!r}."
        )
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
            canonical_versions = await connection.scalar(
                text("SELECT count(*) FROM canonical_opportunity_versions")
            )
            cursor = (
                await connection.execute(
                    text(
                        "SELECT next_start_record_num, total_results, last_page_size "
                        "FROM source_discovery_cursors"
                    )
                )
            ).one()
        assert canonical_versions == 1
        assert cursor.next_start_record_num == 1
        assert cursor.total_results == 2
        assert cursor.last_page_size == 1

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
        await asyncio.to_thread(_remove_file, event_file)
        await engine.dispose()
