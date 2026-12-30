"""Unit tests for Docker worker and scheduler heartbeat healthchecks."""

from contextlib import contextmanager

import pytest

from opportunity_agent.observability import healthcheck


class FakeConnection:
    def __init__(self, active_processes: int) -> None:
        self.active_processes = active_processes

    def scalar(self, statement: object) -> int:
        return self.active_processes


class FakeEngine:
    def __init__(self, active_processes: int) -> None:
        self.connection = FakeConnection(active_processes)
        self.disposed = False

    @contextmanager
    def connect(self):
        yield self.connection

    def dispose(self) -> None:
        self.disposed = True


@pytest.mark.parametrize(
    ("role", "minimum", "active", "expected"),
    [
        ("worker", 2, 2, True),
        ("worker", 2, 1, False),
        ("scheduler", 1, 1, True),
        ("scheduler", 1, 0, False),
    ],
)
def test_process_healthcheck_counts_only_the_required_processes(
    monkeypatch: pytest.MonkeyPatch,
    role: str,
    minimum: int,
    active: int,
    expected: bool,
) -> None:
    fake_engine = FakeEngine(active)
    monkeypatch.setattr(healthcheck, "create_engine", lambda *args, **kwargs: fake_engine)

    result = healthcheck.process_is_healthy(
        role=role,
        minimum_processes=minimum,
        database_url="postgresql+psycopg://test:test@localhost/eventlink_test",
    )

    assert result is expected
    assert fake_engine.disposed is True


def test_process_healthcheck_rejects_unknown_role_and_unsafe_thresholds() -> None:
    with pytest.raises(ValueError, match="role"):
        healthcheck.process_is_healthy(
            role="api",
            database_url="postgresql+psycopg://test:test@localhost/eventlink_test",
        )
    with pytest.raises(ValueError, match="below its safe minimum"):
        healthcheck.process_is_healthy(
            role="worker",
            stale_after_seconds=1,
            database_url="postgresql+psycopg://test:test@localhost/eventlink_test",
        )
