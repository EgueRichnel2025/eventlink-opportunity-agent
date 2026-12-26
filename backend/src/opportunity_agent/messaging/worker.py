"""Dramatiq worker entry point; configure RabbitMQ before importing actor declarations.

Run from ``backend/`` with::

    dramatiq opportunity_agent.messaging.worker --processes 2 --threads 4
"""

from opportunity_agent.configuration import MessagingSettings
from opportunity_agent.messaging.rabbitmq import configure_rabbitmq_broker

broker = configure_rabbitmq_broker(MessagingSettings())

# Import only after set_broker so actor declarations register on the configured broker.
from opportunity_agent.messaging.actors import (  # noqa: E402
    check_source_connector_health,
    discover_source_items,
    reevaluate_ready_match_resolution_cases,
)

__all__ = [
    "broker",
    "check_source_connector_health",
    "discover_source_items",
    "reevaluate_ready_match_resolution_cases",
]
