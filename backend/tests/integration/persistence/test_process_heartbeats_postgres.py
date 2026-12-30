"""PostgreSQL integration coverage for process heartbeat liveness and metrics."""

from __future__ import annotations

import os

import pytest
from prometheus_client import generate_latest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from opportunity_agent.observability.healthcheck import process_is_healthy
from opportunity_agent.observability.metrics import create_api_metrics, refresh_process_metrics
from opportunity_agent.observability.process_heartbeat import ProcessHeartbeatReporter
from opportunity_agent.persistence.database import create_postgres_async_engine


def _gauge_value(rendered: str, metric_name: str, labels: str) -> float:
    for line in rendered.splitlines():
        if line.startswith(metric_name + labels + " "):
            return float(line.rsplit(" ", 1)[1])
    raise AssertionError(f"Metric sample {metric_name}{labels} was not exported.")


@pytest.mark.asyncio
async def test_worker_heartbeat_lifecycle_is_visible_and_stopped_in_metrics() -> None:
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set EVENTLINK_TEST_DATABASE_URL to an isolated PostgreSQL test database.")
    database_name = make_url(database_url).database
    if database_name != "eventlink_stage_c_test":
        pytest.fail("This heartbeat integration test may use only eventlink_stage_c_test.")

    reporter = ProcessHeartbeatReporter(
        database_url=database_url,
        service_name="opportunity-agent-worker",
        role="worker",
        interval_seconds=3_600,
        cleanup_interval_seconds=3_600,
    )
    scheduler_reporter = ProcessHeartbeatReporter(
        database_url=database_url,
        service_name="opportunity-agent-scheduler",
        role="scheduler",
        interval_seconds=3_600,
        cleanup_interval_seconds=3_600,
    )
    engine = create_postgres_async_engine(database_url)
    metrics = create_api_metrics()
    await refresh_process_metrics(engine, metrics)
    baseline_metrics = generate_latest(metrics.registry).decode()
    baseline_worker_count = _gauge_value(
        baseline_metrics,
        "opportunity_agent_process_heartbeats",
        '{role="worker"}',
    )
    baseline_scheduler_count = _gauge_value(
        baseline_metrics,
        "opportunity_agent_process_heartbeats",
        '{role="scheduler"}',
    )
    try:
        reporter.start()
        scheduler_reporter.start()
        assert process_is_healthy(
            role="worker",
            minimum_processes=1,
            database_url=database_url,
        )
        assert process_is_healthy(
            role="scheduler",
            minimum_processes=1,
            database_url=database_url,
        )
        async with engine.connect() as connection:
            row = (
                await connection.execute(
                    text(
                        "SELECT service_name, role, pid, started_at, last_heartbeat_at, stopped_at "
                        "FROM process_heartbeats WHERE process_id = :process_id"
                    ),
                    {"process_id": str(reporter.process_id)},
                )
            ).one()
        assert row.service_name == "opportunity-agent-worker"
        assert row.role == "worker"
        assert row.pid > 0
        assert row.started_at is not None
        assert row.last_heartbeat_at is not None
        assert row.stopped_at is None

        await refresh_process_metrics(engine, metrics)
        live_metrics = generate_latest(metrics.registry).decode()
        assert (
            _gauge_value(
                live_metrics,
                "opportunity_agent_process_heartbeats",
                '{role="worker"}',
            )
            >= baseline_worker_count + 1
        )
        assert (
            _gauge_value(
                live_metrics,
                "opportunity_agent_process_heartbeats",
                '{role="scheduler"}',
            )
            >= baseline_scheduler_count + 1
        )
        assert (
            _gauge_value(
                live_metrics,
                "opportunity_agent_process_heartbeat_database_available",
                "",
            )
            == 1
        )
        assert "process_id" not in live_metrics
        assert "pid" not in live_metrics
    finally:
        reporter.stop()
        scheduler_reporter.stop()
        await engine.dispose()

    stopped_engine = create_postgres_async_engine(database_url)
    try:
        async with stopped_engine.connect() as connection:
            stopped_at = await connection.scalar(
                text("SELECT stopped_at FROM process_heartbeats WHERE process_id = :process_id"),
                {"process_id": str(reporter.process_id)},
            )
        assert stopped_at is not None
        stopped_metrics = create_api_metrics()
        await refresh_process_metrics(stopped_engine, stopped_metrics)
        stopped_rendered = generate_latest(stopped_metrics.registry).decode()
        assert (
            _gauge_value(
                stopped_rendered,
                "opportunity_agent_process_heartbeats",
                '{role="worker"}',
            )
            == baseline_worker_count
        )
        assert (
            _gauge_value(
                stopped_rendered,
                "opportunity_agent_process_heartbeats",
                '{role="scheduler"}',
            )
            == baseline_scheduler_count
        )
    finally:
        await stopped_engine.dispose()


@pytest.mark.asyncio
async def test_concurrent_worker_heartbeats_are_all_persisted_and_counted() -> None:
    """Concurrent process reporters write independent rows without losing liveness."""
    from concurrent.futures import ThreadPoolExecutor

    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set EVENTLINK_TEST_DATABASE_URL to an isolated PostgreSQL test database.")
    if make_url(database_url).database != "eventlink_stage_c_test":
        pytest.fail("This concurrency test may use only eventlink_stage_c_test.")

    engine = create_postgres_async_engine(database_url)
    baseline_metrics = create_api_metrics()
    await refresh_process_metrics(engine, baseline_metrics)
    baseline = _gauge_value(
        generate_latest(baseline_metrics.registry).decode(),
        "opportunity_agent_process_heartbeats",
        '{role="worker"}',
    )
    reporters = [
        ProcessHeartbeatReporter(
            database_url=database_url,
            service_name="opportunity-agent-worker",
            role="worker",
            interval_seconds=3_600,
            cleanup_interval_seconds=3_600,
        )
        for _ in range(6)
    ]
    try:
        with ThreadPoolExecutor(max_workers=len(reporters)) as executor:
            list(executor.map(lambda reporter: reporter.start(), reporters))

        async with engine.connect() as connection:
            persisted = await connection.scalar(
                text(
                    "SELECT count(*) FROM process_heartbeats "
                    "WHERE process_id = ANY(:process_ids) AND stopped_at IS NULL"
                ),
                {"process_ids": [str(reporter.process_id) for reporter in reporters]},
            )
        assert int(persisted or 0) == len(reporters)

        metrics = create_api_metrics()
        await refresh_process_metrics(engine, metrics)
        current = _gauge_value(
            generate_latest(metrics.registry).decode(),
            "opportunity_agent_process_heartbeats",
            '{role="worker"}',
        )
        assert current >= baseline + len(reporters)
    finally:
        with ThreadPoolExecutor(max_workers=len(reporters)) as executor:
            list(executor.map(lambda reporter: reporter.stop(), reporters))
        await engine.dispose()
