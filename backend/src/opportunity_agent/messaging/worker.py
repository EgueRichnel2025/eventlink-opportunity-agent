"""Dramatiq worker entry point; configure RabbitMQ before importing actor declarations.

Run from ``backend/`` with::

    dramatiq opportunity_agent.messaging.worker --processes 2 --threads 4
"""

from opportunity_agent.configuration import MessagingSettings
from opportunity_agent.messaging.rabbitmq import configure_rabbitmq_broker

broker = configure_rabbitmq_broker(MessagingSettings())

# Import only after set_broker so actor declarations register on the configured broker.
from opportunity_agent.messaging.actors import (  # noqa: E402
    acquire_waiting_match_resolution_evidence,
    check_source_connector_health,
    discover_source_items,
    reevaluate_ready_match_resolution_cases,
    sync_himalayas_listing_statuses,
    sync_jobicy_listing_statuses,
)

# Declare the primary, delayed, and dead-letter queues before Dramatiq starts
# concurrent consumer threads. This avoids startup races on the auxiliary queues.
broker.declare_queue(  # pyright: ignore[reportUnknownMemberType]
    "source-connectors", ensure=True
)

__all__ = [
    "acquire_waiting_match_resolution_evidence",
    "broker",
    "check_source_connector_health",
    "discover_source_items",
    "reevaluate_ready_match_resolution_cases",
    "sync_himalayas_listing_statuses",
    "sync_jobicy_listing_statuses",
]
