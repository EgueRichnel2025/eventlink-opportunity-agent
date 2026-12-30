"""Tests for process heartbeat and SQLAlchemy pool metrics."""

from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import cast

import pytest
from prometheus_client import generate_latest
from sqlalchemy.ext.asyncio import AsyncEngine

from opportunity_agent.observability.metrics import create_api_metrics, refresh_process_metrics


class FakeResult:
    def __iter__(self) -> Iterator[tuple[str, int, float]]:
        return iter((("worker", 2, 11.5), ("scheduler", 1, 7.0)))


class FakeConnection:
    async def execute(self, statement: object) -> FakeResult:
        return FakeResult()


class FakePool:
    def size(self) -> int:
        return 3

    def checkedout(self) -> int:
        return 1

    def checkedin(self) -> int:
        return 2

    def overflow(self) -> int:
        return 0


class FakeEngine:
    pool = FakePool()

    @asynccontextmanager
    async def connect(self):
        yield FakeConnection()


@pytest.mark.asyncio
async def test_process_metrics_expose_role_counts_and_pool_usage_without_ids() -> None:
    metrics = create_api_metrics()
    await refresh_process_metrics(cast(AsyncEngine, FakeEngine()), metrics, max_overflow=2)

    rendered = generate_latest(metrics.registry).decode()
    assert 'opportunity_agent_process_heartbeats{role="worker"} 2.0' in rendered
    assert 'opportunity_agent_process_heartbeats{role="scheduler"} 1.0' in rendered
    assert 'opportunity_agent_process_heartbeat_oldest_age_seconds{role="worker"} 11.5' in rendered
    assert 'opportunity_agent_postgres_pool_connections{state="configured"} 3.0' in rendered
    assert 'opportunity_agent_postgres_pool_connections{state="checked_out"} 1.0' in rendered
    assert 'opportunity_agent_postgres_pool_connections{state="max_allowed"} 5.0' in rendered
    assert "opportunity_agent_process_heartbeat_database_available 1.0" in rendered
    assert "process_id" not in rendered
    assert "pid" not in rendered


@pytest.mark.asyncio
async def test_process_metrics_fail_closed_when_heartbeat_table_is_unavailable() -> None:
    metrics = create_api_metrics()

    class FailingConnection:
        async def execute(self, statement: object) -> FakeResult:
            from sqlalchemy.exc import OperationalError

            raise OperationalError("SELECT", {}, RuntimeError("database unavailable"))

    class FailingEngine(FakeEngine):
        @asynccontextmanager
        async def connect(self):
            yield FailingConnection()

    await refresh_process_metrics(cast(AsyncEngine, FailingEngine()), metrics)

    rendered = generate_latest(metrics.registry).decode()
    assert "opportunity_agent_process_heartbeat_database_available 0.0" in rendered
    assert 'opportunity_agent_process_heartbeats{role="worker"} 0.0' in rendered
