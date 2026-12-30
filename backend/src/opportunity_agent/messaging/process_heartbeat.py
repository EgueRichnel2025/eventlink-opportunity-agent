"""Dramatiq lifecycle adapter for per-process PostgreSQL heartbeats."""

from dramatiq.brokers.rabbitmq import RabbitmqBroker
from dramatiq.middleware import Middleware

from opportunity_agent.configuration import WorkerRuntimeSettings
from opportunity_agent.observability.process_heartbeat import ProcessHeartbeatReporter


class ProcessHeartbeatMiddleware(Middleware):
    """Start and stop one heartbeat reporter in each actual Dramatiq worker process."""

    def __init__(self, settings: WorkerRuntimeSettings | None = None) -> None:
        self._settings = settings or WorkerRuntimeSettings()
        self._reporter: ProcessHeartbeatReporter | None = None

    def after_worker_boot(self, broker: RabbitmqBroker, worker: object) -> None:
        """Start liveness publication only after the child worker process is booted."""
        self._reporter = ProcessHeartbeatReporter(
            database_url=self._settings.require_database_url(),
            service_name="opportunity-agent-worker",
            role="worker",
        )
        self._reporter.start()

    def after_worker_shutdown(self, broker: RabbitmqBroker, worker: object) -> None:
        """Mark process stopped after Dramatiq has drained its worker threads."""
        reporter = self._reporter
        self._reporter = None
        if reporter is not None:
            reporter.stop()


__all__ = ["ProcessHeartbeatMiddleware"]
