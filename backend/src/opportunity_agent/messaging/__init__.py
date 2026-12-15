"""Messaging adapters and components for Opportunity Agent."""

from .rabbitmq import configure_rabbitmq_broker
from .source_connector_task_service import SourceConnectorTaskService

__all__ = ["SourceConnectorTaskService", "configure_rabbitmq_broker"]
