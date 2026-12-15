"""RabbitMQ broker construction for independently deployed Dramatiq processes."""

import dramatiq
from dramatiq.brokers.rabbitmq import RabbitmqBroker

from opportunity_agent.configuration import MessagingSettings


def configure_rabbitmq_broker(settings: MessagingSettings) -> RabbitmqBroker:
    """Install an explicitly configured RabbitMQ broker as Dramatiq's process broker."""
    broker = RabbitmqBroker(url=settings.require_url(), confirm_delivery=True)
    dramatiq.set_broker(broker)
    return broker


__all__ = ["configure_rabbitmq_broker"]
