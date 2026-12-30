"""Unit tests for safe process heartbeat configuration and lifecycle."""

from contextlib import contextmanager
from uuid import UUID

import pytest

from opportunity_agent.observability import process_heartbeat
from opportunity_agent.observability.process_heartbeat import ProcessHeartbeatReporter


class FakeConnection:
    def __init__(self) -> None:
        self.statements: list[object] = []

    def execute(self, statement: object) -> None:
        self.statements.append(statement)


class FakeEngine:
    def __init__(self) -> None:
        self.connection = FakeConnection()
        self.disposed = False

    @contextmanager
    def begin(self):
        yield self.connection

    def dispose(self) -> None:
        self.disposed = True


def test_reporter_validates_bounded_role_and_service_name() -> None:
    with pytest.raises(ValueError, match="role"):
        ProcessHeartbeatReporter(
            database_url="postgresql+psycopg://test:test@localhost/eventlink_test",
            service_name="opportunity-agent-worker",
            role="api",
        )

    with pytest.raises(ValueError, match="service name"):
        ProcessHeartbeatReporter(
            database_url="postgresql+psycopg://test:test@localhost/eventlink_test",
            service_name="arbitrary-process-name",
            role="worker",
        )
    with pytest.raises(ValueError, match="must match"):
        ProcessHeartbeatReporter(
            database_url="postgresql+psycopg://test:test@localhost/eventlink_test",
            service_name="opportunity-agent-scheduler",
            role="worker",
        )

    with pytest.raises(ValueError, match="minimums"):
        ProcessHeartbeatReporter(
            database_url="postgresql+psycopg://test:test@localhost/eventlink_test",
            service_name="opportunity-agent-worker",
            role="worker",
            interval_seconds=0.5,
        )


def test_reporter_accepts_plain_postgresql_url_and_normalizes_driver(monkeypatch) -> None:
    captured: dict[str, object] = {}
    fake_engine = FakeEngine()

    def capture_engine(url: object, **kwargs: object) -> FakeEngine:
        captured["url"] = url
        captured["kwargs"] = kwargs
        return fake_engine

    monkeypatch.setattr(process_heartbeat, "create_engine", capture_engine)
    reporter = ProcessHeartbeatReporter(
        database_url="postgresql://test:test@localhost/eventlink_test",
        service_name="opportunity-agent-worker",
        role="worker",
    )

    assert captured["url"].__str__().startswith("postgresql+psycopg://")
    assert captured["kwargs"]["hide_parameters"] is True  # type: ignore[index]
    assert isinstance(reporter.process_id, UUID)
    reporter.stop()
    assert fake_engine.disposed is True


def test_start_writes_immediate_heartbeat_and_stop_marks_process_stopped(monkeypatch) -> None:
    fake_engine = FakeEngine()
    monkeypatch.setattr(process_heartbeat, "create_engine", lambda url, **kwargs: fake_engine)
    reporter = ProcessHeartbeatReporter(
        database_url="postgresql+psycopg://test:test@localhost/eventlink_test",
        service_name="opportunity-agent-scheduler",
        role="scheduler",
        interval_seconds=3_600,
    )

    reporter.start()
    assert len(fake_engine.connection.statements) == 1  # Initial heartbeat only; no daily prune.
    reporter.stop()

    assert len(fake_engine.connection.statements) == 2  # Final stopped_at update.
    assert fake_engine.disposed is True


def test_reporter_treats_database_outage_as_best_effort_and_stops_cleanly(
    monkeypatch,
    caplog,
) -> None:
    import logging

    from sqlalchemy.exc import OperationalError

    class UnavailableEngine:
        disposed = False

        @contextmanager
        def begin(self):
            raise OperationalError("heartbeat", {}, RuntimeError("postgres unavailable"))
            yield  # pragma: no cover

        def dispose(self) -> None:
            self.disposed = True

    fake_engine = UnavailableEngine()
    monkeypatch.setattr(process_heartbeat, "create_engine", lambda url, **kwargs: fake_engine)
    reporter = ProcessHeartbeatReporter(
        database_url="postgresql+psycopg://test:test@localhost/eventlink_test",
        service_name="opportunity-agent-worker",
        role="worker",
        interval_seconds=3_600,
    )

    with caplog.at_level(logging.WARNING):
        reporter.start()
        reporter.stop()

    assert fake_engine.disposed is True
    assert "Could not refresh process heartbeat." in caplog.text
    assert "Could not mark process heartbeat as stopped." in caplog.text
    assert "postgres unavailable" not in caplog.text
