"""RabbitMQ broker construction with validated W3C trace propagation."""

from typing import Any, cast

import dramatiq

from opportunity_agent.configuration import (
    MessagingSettings,
    ObservabilitySettings,
    WorkerRuntimeSettings,
)
from opportunity_agent.messaging.process_heartbeat import ProcessHeartbeatMiddleware
from opportunity_agent.messaging.tracing_rabbitmq import (
    TraceContextMiddleware,
    TracingRabbitmqBroker,
)
from opportunity_agent.observability.tracing import configure_tracing


def configure_rabbitmq_broker(
    settings: MessagingSettings,
    *,
    service_name: str = "opportunity-agent-worker",
) -> TracingRabbitmqBroker:
    """Install the RabbitMQ broker with dedicated W3C trace headers and worker spans."""
    provider = configure_tracing(
        service_name=service_name,
        settings=ObservabilitySettings(),
    )
    broker = TracingRabbitmqBroker(url=settings.require_url(), confirm_delivery=True)
    cast(Any, broker).add_middleware(TraceContextMiddleware(provider))
    cast(Any, broker).add_middleware(ProcessHeartbeatMiddleware(WorkerRuntimeSettings()))
    dramatiq.set_broker(broker)
    return broker


__all__ = ["configure_rabbitmq_broker"]
