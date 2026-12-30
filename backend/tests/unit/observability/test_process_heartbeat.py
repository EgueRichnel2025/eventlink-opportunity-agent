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

    # Capture this component's logger directly: unrelated tests may configure the
    # root/opportunity_agent logger hierarchy, but must not hide outage diagnostics.
    messages: list[str] = []

    class WarningCapture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            messages.append(record.getMessage())

    logger = process_heartbeat.logger
    previous_level = logger.level
    previous_disabled = logger.disabled
    previous_global_disable = logging.root.manager.disable
    handler = WarningCapture(level=logging.WARNING)
    # Keep global logging state from another test from suppressing this assertion.
    logging.disable(logging.NOTSET)
    logger.disabled = False
    logger.setLevel(logging.WARNING)
    logger.addHandler(handler)
    try:
        reporter.start()
        reporter.stop()
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous_level)
        logger.disabled = previous_disabled
        logging.disable(previous_global_disable)

    assert fake_engine.disposed is True
    assert "Could not refresh process heartbeat." in messages
    assert "Could not mark process heartbeat as stopped." in messages
    assert all("postgres unavailable" not in message for message in messages)
