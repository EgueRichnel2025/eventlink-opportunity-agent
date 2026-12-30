"""RabbitMQ AMQP header propagation and independent Dramatiq worker traces."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from threading import RLock, get_ident
from typing import Any, cast

import dramatiq.brokers.rabbitmq as rabbitmq_module
from dramatiq.brokers.rabbitmq import RabbitmqBroker
from dramatiq.message import Message
from dramatiq.middleware import Middleware
from opentelemetry import context as otel_context
from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import Link, Span, SpanKind, Status, StatusCode

from opportunity_agent.observability.tracing import (
    extract_trace_context,
    inject_trace_context,
    shutdown_tracing,
    validated_trace_context,
)

rabbitmq: Any = cast(Any, rabbitmq_module)

TRACE_CONTEXT_OPTION = "_opportunity_agent_trace_context"


def _carrier_from_message(message: Message[Any]) -> dict[str, str] | None:
    """Return only a valid W3C context previously read from AMQP headers."""
    raw_context = message.options.get(TRACE_CONTEXT_OPTION)
    if not isinstance(raw_context, Mapping):
        return None
    return validated_trace_context(cast(Mapping[str, object], raw_context))


def _headers_for_publish(message: Message[Any]) -> dict[str, str] | None:
    """Preserve the original retry context or inject the currently active producer span."""
    existing = message.options.get(TRACE_CONTEXT_OPTION)
    if existing is not None:
        original_carrier = _carrier_from_message(message)
        return original_carrier or None
    carrier: dict[str, str] = {}
    inject_trace_context(carrier)
    safe_carrier = validated_trace_context(carrier)
    return safe_carrier or None


class TraceContextMiddleware(Middleware):
    """Create a separate consumer trace linked to the producer's W3C context."""

    def __init__(self, tracer_provider: TracerProvider) -> None:
        self._tracer_provider = tracer_provider
        self._tracer = tracer_provider.get_tracer("opportunity_agent.dramatiq")
        self._lock = RLock()
        self._active_spans: dict[tuple[int, str], tuple[Span, object]] = {}

    def before_process_message(self, broker: RabbitmqBroker, message: Message[Any]) -> None:
        """Start one independent worker trace with a causal span link when available."""
        carrier = _carrier_from_message(message)
        producer_context = extract_trace_context(carrier)
        links = (
            [Link(producer_context, attributes={"messaging.operation.name": "publish"})]
            if producer_context is not None
            else []
        )
        span = self._tracer.start_span(
            name=f"dramatiq.process {message.actor_name}",
            context=Context(),
            kind=SpanKind.CONSUMER,
            links=links,
            attributes={
                "messaging.system": "rabbitmq",
                "messaging.destination.name": message.queue_name,
                "messaging.operation.name": "process",
                "messaging.message.id": message.message_id,
                "messaging.destination.partition.id": "source-connectors",
                "app.component": "worker",
            },
        )
        token = otel_context.attach(trace.set_span_in_context(span, Context()))
        key = (get_ident(), message.message_id)
        with self._lock:
            self._active_spans[key] = (span, token)

    def after_worker_shutdown(self, broker: RabbitmqBroker, worker: object) -> None:
        """Flush bounded worker span batches after all message threads have stopped."""
        shutdown_tracing(self._tracer_provider)

    def after_skip_message(self, broker: RabbitmqBroker, message: Message[Any]) -> None:
        """Close a worker span when middleware skips delivery before actor execution."""
        key = (get_ident(), message.message_id)
        with self._lock:
            active = self._active_spans.pop(key, None)
        if active is None:
            return
        span, token = active
        try:
            span.set_attribute("app.outcome", "cancelled")
        finally:
            otel_context.detach(cast(Any, token))
            span.end()

    def after_process_message(
        self,
        broker: RabbitmqBroker,
        message: Message[Any],
        *,
        result: object | None = None,
        exception: BaseException | None = None,
    ) -> None:
        """End the worker span with a safe outcome and no exception message payload."""
        key = (get_ident(), message.message_id)
        with self._lock:
            active = self._active_spans.pop(key, None)
        if active is None:
            return
        span, token = active
        try:
            if exception is None:
                span.set_attribute("app.outcome", "success")
            else:
                span.set_attribute("app.outcome", "error")
                span.set_attribute("error.type", type(exception).__name__)
                span.set_status(Status(StatusCode.ERROR))
        finally:
            otel_context.detach(cast(Any, token))
            span.end()


class _TracingRabbitmqConsumer(rabbitmq._RabbitmqConsumer):  # pyright: ignore[reportPrivateUsage]
    """Read the two approved trace fields from AMQP properties, not the message body."""

    def __next__(self) -> Any:
        try:
            consumer = cast(Any, self)
            method, properties, body = cast(tuple[Any, Any, bytes], next(consumer.iterator))
            if method is None:
                return None
        except (
            rabbitmq.pika.exceptions.AMQPConnectionError,
            rabbitmq.pika.exceptions.AMQPChannelError,
        ) as error:
            raise rabbitmq.ConnectionClosed(error) from None

        try:
            message_class = cast(Any, Message)
            message = cast(Message[Any], message_class.decode(body))
        except rabbitmq.DecodeError:
            consumer = cast(Any, self)
            consumer.logger.exception(
                "Failed to decode message using encoder %r.", rabbitmq.get_encoder()
            )
            consumer._nack(method.delivery_tag)
            return None

        raw_headers = getattr(properties, "headers", None)
        headers = (
            validated_trace_context(cast(Mapping[str, object], raw_headers))
            if isinstance(raw_headers, Mapping)
            else {}
        )
        options = dict(message.options)
        options.pop(TRACE_CONTEXT_OPTION, None)
        if headers:
            options[TRACE_CONTEXT_OPTION] = headers
        message = replace(message, options=options)
        rabbit_message = rabbitmq._RabbitmqMessage(
            method.redelivered,
            method.delivery_tag,
            message,
        )
        consumer = cast(Any, self)
        consumer.known_tags.add(method.delivery_tag)
        return rabbit_message


class TracingRabbitmqBroker(RabbitmqBroker):
    """RabbitMQ broker that stores trace context in AMQP headers, never task arguments."""

    consumer_class: Any = _TracingRabbitmqConsumer  # pyright: ignore[reportAssignmentType]

    def enqueue(self, message: Message[Any], *, delay: int | None = None) -> Message[Any]:
        """Publish persistent Dramatiq messages with only W3C trace headers attached."""
        broker = cast(Any, self)
        canonical_queue_name = message.queue_name
        queue_name = canonical_queue_name
        if delay is not None:
            queue_name = rabbitmq.dq_name(queue_name)
            message_eta = rabbitmq.current_millis() + delay
            message_value = cast(Any, message)
            message = cast(
                Message[Any],
                message_value.copy(
                    queue_name=queue_name,
                    options={"eta": message_eta},
                ),
            )

        attempts = 0
        while True:
            try:
                broker.declare_queue(canonical_queue_name, ensure=True)
                broker.emit_before("enqueue", message, delay)
                headers = _headers_for_publish(message)
                payload_options = {
                    key: value
                    for key, value in message.options.items()
                    if key != TRACE_CONTEXT_OPTION
                }
                payload_message = replace(message, options=payload_options)
                broker.channel.basic_publish(
                    exchange="",
                    routing_key=queue_name,
                    body=payload_message.encode(),
                    properties=rabbitmq.pika.BasicProperties(
                        delivery_mode=2,
                        priority=message.options.get("broker_priority"),
                        headers=headers,
                    ),
                )
                broker.emit_after("enqueue", message, delay)
                return message
            except (
                rabbitmq.pika.exceptions.AMQPConnectionError,
                rabbitmq.pika.exceptions.AMQPChannelError,
            ) as error:
                del broker.connection
                if getattr(error, "reply_code", None) == 404:
                    broker.queues.remove(rabbitmq.q_name(queue_name))
                attempts += 1
                if attempts > rabbitmq.MAX_ENQUEUE_ATTEMPTS:
                    raise rabbitmq.ConnectionClosed(error) from None
                broker.logger.debug(
                    "Retrying enqueue due to closed connection. [%d/%d]",
                    attempts,
                    rabbitmq.MAX_ENQUEUE_ATTEMPTS,
                )


__all__ = [
    "TRACE_CONTEXT_OPTION",
    "TraceContextMiddleware",
    "TracingRabbitmqBroker",
]
