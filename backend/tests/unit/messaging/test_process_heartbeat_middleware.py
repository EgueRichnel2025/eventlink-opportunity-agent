"""Tests for the Dramatiq process-heartbeat lifecycle adapter."""

from uuid import UUID

from opportunity_agent.configuration import WorkerRuntimeSettings
from opportunity_agent.messaging.process_heartbeat import ProcessHeartbeatMiddleware


def test_middleware_starts_and_stops_one_worker_reporter(monkeypatch) -> None:
    instances = []

    class FakeReporter:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs
            self.started = False
            self.stopped = False
            self.process_id = UUID(int=1)
            instances.append(self)

        def start(self) -> None:
            self.started = True

        def stop(self) -> None:
            self.stopped = True

    monkeypatch.setattr(
        "opportunity_agent.messaging.process_heartbeat.ProcessHeartbeatReporter",
        FakeReporter,
    )
    settings = WorkerRuntimeSettings(
        database_url="postgresql+psycopg://test:test@localhost/eventlink_test"
    )
    middleware = ProcessHeartbeatMiddleware(settings)

    middleware.after_worker_boot(None, object())  # type: ignore[arg-type]
    middleware.after_worker_shutdown(None, object())  # type: ignore[arg-type]

    assert len(instances) == 1
    assert instances[0].kwargs["service_name"] == "opportunity-agent-worker"
    assert instances[0].kwargs["role"] == "worker"
    assert instances[0].started is True
    assert instances[0].stopped is True
