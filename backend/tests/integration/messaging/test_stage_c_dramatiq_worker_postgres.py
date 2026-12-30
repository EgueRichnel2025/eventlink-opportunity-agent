"""RabbitMQ/Dramatiq worker integration test for the scholarship-only Stage C path."""

from __future__ import annotations

import asyncio
import contextlib
import os
import signal
import sys
import tempfile
from pathlib import Path
from typing import cast
from urllib.parse import unquote, urlsplit

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from tests.integration.messaging.test_stage_c_scholarship_pipeline_postgres import (
    _seed_profile,
    _seed_source,
)

import opportunity_agent.messaging.worker  # noqa: F401
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.messaging.actors import discover_source_items
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)

_BACKEND_ROOT = Path(__file__).resolve().parents[3]
_BOOTSTRAP_MODULE = "tests.integration.messaging.stage_c_dramatiq_worker_bootstrap"


def _read_attempt_count(path: Path) -> int:
    try:
        return int(path.read_text())
    except FileNotFoundError, ValueError:
        return 0


def _remove_file(path: Path) -> None:
    path.unlink(missing_ok=True)


async def _table_counts(engine) -> dict[str, int]:
    async with engine.connect() as connection:
        names = (
            "source_items",
            "source_item_observations",
            "source_field_assessments",
            "source_item_validation_assessments",
            "source_item_deduplication_decisions",
            "canonical_opportunities",
            "source_discovery_cursors",
        )
        counts: dict[str, int] = {}
        for name in names:
            counts[name] = cast(
                int,
                await connection.scalar(text(f'SELECT count(*) FROM "{name}"')),
            )
        return counts


@pytest.mark.asyncio
async def test_scholarship_stage_c_runs_through_dramatiq_with_retry_and_cursor() -> None:
    """Deliver a real RabbitMQ task and verify retry-safe end-to-end persistence."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    broker_url = os.environ.get("RABBITMQ_URL")
    if not database_url or not broker_url:
        pytest.skip("Set the dedicated PostgreSQL test URL and RabbitMQ vhost URL.")

    db_url = make_url(database_url)
    broker_parts = urlsplit(broker_url)
    vhost = unquote(broker_parts.path.lstrip("/"))
    if db_url.database != "eventlink_stage_c_test" or not db_url.database.endswith("_test"):
        pytest.fail("The Dramatiq integration test may use only eventlink_stage_c_test.")
    if vhost != "stage_c_test":
        pytest.fail("The Dramatiq integration test may use only RabbitMQ vhost stage_c_test.")
    if db_url.drivername == "postgresql":
        db_url = db_url.set(drivername="postgresql+psycopg")
    engine = create_postgres_async_engine(db_url)
    session_factory = create_async_session_factory(engine)

    worker_process: asyncio.subprocess.Process | None = None
    attempt_fd, attempt_name = tempfile.mkstemp(prefix="stage-c-dramatiq-attempt-")
    os.close(attempt_fd)
    attempt_path = Path(attempt_name)
    try:
        async with engine.begin() as connection:
            table_result = await connection.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
                )
            )
            table_names = [row[0] for row in table_result.fetchall()]
            if table_names:
                quoted = ", ".join('"' + name.replace('"', '""') + '"' for name in table_names)
                await connection.execute(text(f"TRUNCATE TABLE {quoted} CASCADE"))

        await _seed_profile(session_factory)
        source_id = new_entity_id()
        await _seed_source(
            session_factory,
            source_id=source_id,
            source_name="Controlled Dramatiq scholarship test source",
            include_title_authority=True,
        )

        env = os.environ.copy()
        env.update(
            {
                "EVENTLINK_DATABASE_URL": database_url,
                "VALIDATION_ENGINE_ENFORCED_CATEGORIES": "scholarship",
                "VALIDATION_ENGINE_CONTEXT_KEY": "general",
                "STAGE_C_TEST_SOURCE_ID": str(source_id),
                "STAGE_C_TEST_ATTEMPT_FILE": str(attempt_path),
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
            "1",
            f"--path={_BACKEND_ROOT}",
            "--queues=source-connectors",
            "opportunity_agent.messaging.worker",
            _BOOTSTRAP_MODULE,
        ]
        worker_process = await asyncio.create_subprocess_exec(
            *command,
            cwd=_BACKEND_ROOT,
            env=env,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
            start_new_session=True,
        )

        # The test producer uses the real production actor and the same isolated
        # RabbitMQ vhost; only the worker process has its connector settings patched.
        await asyncio.sleep(1.0)
        if worker_process.returncode is not None:
            pytest.fail("Isolated Dramatiq worker exited before task submission.")

        discover_source_items.send(
            source_id=str(source_id),
            purpose="opportunity_discovery",
            limit=10,
            job_id=str(new_entity_id()),
            keyword="scholarship",
        )

        deadline = asyncio.get_running_loop().time() + 30.0
        final_counts: dict[str, int] = {}
        attempts = 0
        while asyncio.get_running_loop().time() < deadline:
            attempts = await asyncio.to_thread(_read_attempt_count, attempt_path)
            final_counts = await _table_counts(engine)
            if attempts >= 2 and final_counts["source_discovery_cursors"] == 1:
                break
            if worker_process.returncode is not None:
                pytest.fail("Isolated Dramatiq worker exited during task processing.")
            await asyncio.sleep(0.25)

        assert attempts == 2, f"Expected one failed attempt and one retry; got {attempts}."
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
        if worker_process is not None and worker_process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(worker_process.pid, signal.SIGTERM)
            try:
                await asyncio.wait_for(worker_process.wait(), timeout=5)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(worker_process.pid, signal.SIGKILL)
                await worker_process.wait()
        await asyncio.to_thread(_remove_file, attempt_path)
        await engine.dispose()
