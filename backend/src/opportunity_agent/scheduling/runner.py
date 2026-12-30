"""Standalone scheduler entry point; run exactly one instance for a deployment.

Run from ``backend/`` with::

    python -m opportunity_agent.scheduling.runner

This process enqueues jobs and writes compact lifecycle events to PostgreSQL. Source
endpoint I/O and governance checks remain in the separate Dramatiq worker process.
"""

import asyncio
import logging

from opportunity_agent.configuration import (
    MessagingSettings,
    ObservabilitySettings,
    SourceAutomationSettings,
    SourceConnectorSettings,
    WorkerRuntimeSettings,
)
from opportunity_agent.messaging.rabbitmq import configure_rabbitmq_broker
from opportunity_agent.observability.process_heartbeat import ProcessHeartbeatReporter
from opportunity_agent.observability.tracing import configure_tracing, shutdown_tracing
from opportunity_agent.scheduling.job_history_dispatch_observer import (
    PostgresJobHistoryDispatchObserver,
)
from opportunity_agent.scheduling.source_connector_scheduler import (
    build_source_connector_scheduler,
)

logger = logging.getLogger(__name__)


def main() -> None:
    """Configure RabbitMQ and start operator-configured connector/resolution jobs."""
    tracing_provider = configure_tracing(
        service_name="opportunity-agent-scheduler",
        settings=ObservabilitySettings(),
    )
    configure_rabbitmq_broker(MessagingSettings(), service_name="opportunity-agent-scheduler")

    # Import actors only after the process-wide RabbitMQ broker has been installed.
    from opportunity_agent.messaging.actors import (  # noqa: PLC0415
        acquire_waiting_match_resolution_evidence,
        check_source_connector_health,
        discover_source_items,
        reevaluate_ready_match_resolution_cases,
    )

    registry = SourceConnectorSettings().create_registry()
    try:
        configured_sources = registry.source_ids
    finally:
        asyncio.run(registry.aclose())
    automation_settings = SourceAutomationSettings()
    if (
        not configured_sources
        and automation_settings.match_resolution_interval_seconds is None
        and automation_settings.match_resolution_acquisition_interval_seconds is None
    ):
        raise RuntimeError(
            "Configure SOURCE_CONNECTOR_RSS_FEEDS or enable "
            "a SOURCE_AUTOMATION_MATCH_RESOLUTION_* schedule before the scheduler starts."
        )

    scheduler = build_source_connector_scheduler(
        source_ids=configured_sources,
        health_task=check_source_connector_health,
        discovery_task=discover_source_items,
        settings=automation_settings,
        match_resolution_task=reevaluate_ready_match_resolution_cases,
        match_resolution_acquisition_task=acquire_waiting_match_resolution_evidence,
        job_history_dispatch_observer=PostgresJobHistoryDispatchObserver(),
    )
    logger.info(
        "Starting opportunity automation scheduler.",
        extra={
            "configured_source_count": len(configured_sources),
            "match_resolution_schedule_enabled": (
                automation_settings.match_resolution_interval_seconds is not None
            ),
            "match_resolution_acquisition_schedule_enabled": (
                automation_settings.match_resolution_acquisition_interval_seconds is not None
            ),
        },
    )
    heartbeat = ProcessHeartbeatReporter(
        database_url=WorkerRuntimeSettings().require_database_url(),
        service_name="opportunity-agent-scheduler",
        role="scheduler",
    )
    heartbeat.start()
    try:
        scheduler.start()  # pyright: ignore[reportUnknownMemberType]
    except KeyboardInterrupt, SystemExit:
        logger.info("Stopping source connector scheduler.")
        scheduler.shutdown(wait=True)
    finally:
        heartbeat.stop()
        shutdown_tracing(tracing_provider)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
