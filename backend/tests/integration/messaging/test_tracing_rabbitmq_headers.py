"""Real RabbitMQ contract test for W3C trace headers on the isolated test vhost."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from dramatiq.brokers.rabbitmq import dq_name, xq_name
from dramatiq.message import Message
from opentelemetry import propagate
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from opportunity_agent.messaging.tracing_rabbitmq import (
    TRACE_CONTEXT_OPTION,
    TracingRabbitmqBroker,
)


def test_w3c_trace_context_round_trips_in_amqp_headers_not_message_body() -> None:
    """A real broker round-trip preserves only validated trace headers outside payload."""
    broker_url = os.getenv("RABBITMQ_TEST_URL")
    if not broker_url:
        pytest.skip("Set RABBITMQ_TEST_URL to an isolated RabbitMQ test vhost.")

    propagate.set_global_textmap(TraceContextTextMapPropagator())
    provider = TracerProvider()
    tracer = provider.get_tracer("opportunity-agent-rabbitmq-integration")
    broker = TracingRabbitmqBroker(url=broker_url, confirm_delivery=True)
    queue_name = f"trace-context-test-{uuid4()}"
    consumer = None
    message = Message(
        queue_name=queue_name,
        actor_name="test_trace_context",
        args=("opaque-test-argument",),
        kwargs={},
        options={"safe_test_option": "preserved"},
    )
    try:
        with tracer.start_as_current_span("scheduler.producer"):
            broker.enqueue(message)
        consumer = broker.consume(queue_name, prefetch=1, timeout=5_000)
        received = next(consumer)

        assert received is not None
        assert received.args == message.args
        assert received.options["safe_test_option"] == "preserved"
        carrier = received.options[TRACE_CONTEXT_OPTION]
        assert set(carrier) <= {"traceparent", "tracestate"}
        assert "traceparent" in carrier
        assert "baggage" not in received.options
        assert "authorization" not in received.options
        consumer.ack(received)
    finally:
        if consumer is not None:
            consumer.close()
        try:
            broker.channel.queue_delete(queue_name)
            broker.channel.queue_delete(dq_name(queue_name))
            broker.channel.queue_delete(xq_name(queue_name))
        finally:
            broker.close()
            provider.shutdown()
