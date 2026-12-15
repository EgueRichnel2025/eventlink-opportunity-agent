"""Standalone scheduler entry point; run exactly one instance for a deployment.

Run from ``backend/`` with::

    python -m opportunity_agent.scheduling.runner

This process only enqueues jobs. It does not connect to PostgreSQL or contact source
endpoints; those operations belong to the separate Dramatiq worker process.
"""

import asyncio
import logging

from opportunity_agent.configuration import (
    MessagingSettings,
    SourceAutomationSettings,
    SourceConnectorSettings,
)
from opportunity_agent.messaging.rabbitmq import configure_rabbitmq_broker
from opportunity_agent.scheduling.source_connector_scheduler import (
    build_source_connector_scheduler,
)

logger = logging.getLogger(__name__)


def main() -> None:
    """Configure RabbitMQ and start interval jobs for the operator allowlist."""
    configure_rabbitmq_broker(MessagingSettings())

    # Import actors only after the process-wide RabbitMQ broker has been installed.
    from opportunity_agent.messaging.actors import (  # noqa: PLC0415
        check_source_connector_health,
        discover_source_items,
    )

    registry = SourceConnectorSettings().create_registry()
    try:
        configured_sources = registry.source_ids
    finally:
        asyncio.run(registry.aclose())
    if not configured_sources:
        raise RuntimeError(
            "SOURCE_CONNECTOR_RSS_FEEDS must contain at least one connector before "
            "the scheduler can start."
        )

    scheduler = build_source_connector_scheduler(
        source_ids=configured_sources,
        health_task=check_source_connector_health,
        discovery_task=discover_source_items,
        settings=SourceAutomationSettings(),
    )
    logger.info(
        "Starting source connector scheduler.",
        extra={"configured_source_count": len(configured_sources)},
    )
    try:
        scheduler.start()  # pyright: ignore[reportUnknownMemberType]
    except KeyboardInterrupt, SystemExit:
        logger.info("Stopping source connector scheduler.")
        scheduler.shutdown(wait=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
