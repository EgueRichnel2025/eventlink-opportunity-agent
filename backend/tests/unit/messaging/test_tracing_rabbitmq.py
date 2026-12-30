"""Tests for AMQP trace headers and independent worker span links."""

import logging
from typing import Any

from dramatiq.message import Message
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pika import BasicProperties

from opportunity_agent.messaging.tracing_rabbitmq import (
    TRACE_CONTEXT_OPTION,
    TraceContextMiddleware,
    TracingRabbitmqBroker,
    _TracingRabbitmqConsumer,
)


class FakeChannel:
    def __init__(self) -> None:
        self.published: list[dict[str, Any]] = []

    def basic_publish(self, **kwargs: Any) -> None:
        self.published.append(kwargs)


class FakeTracingBroker(TracingRabbitmqBroker):
    def __init__(self) -> None:
        self._test_channel = FakeChannel()
        self.logger = logging.getLogger("test.tracing-rabbitmq")

    @property
    def channel(self) -> FakeChannel:
        return self._test_channel

    def declare_queue(self, queue_name: str, *, ensure: bool = False) -> None:
        return None

    def emit_before(self, event_name: str, *args: object) -> None:
        return None

    def emit_after(self, event_name: str, *args: object) -> None:
        return None


def make_provider() -> tuple[TracerProvider, InMemorySpanExporter]:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider, exporter


def make_message(options: dict[str, object] | None = None) -> Message[Any]:
    return Message(
        queue_name="source-connectors",
        actor_name="discover_source_items",
        args=("opaque-source",),
        kwargs={},
        options=options or {},
    )


def test_broker_sends_only_traceparent_and_tracestate_as_amqp_headers() -> None:
    provider, _ = make_provider()
    broker = FakeTracingBroker()
    message = make_message()

    with provider.get_tracer("scheduler-test").start_as_current_span("scheduler-dispatch"):
        broker.enqueue(message)

    published = broker.channel.published[0]
    headers = published["properties"].headers
    assert set(headers) <= {"traceparent", "tracestate"}
    assert "traceparent" in headers
    body_message = Message.decode(published["body"])
    assert TRACE_CONTEXT_OPTION not in body_message.options
    assert body_message.args == message.args
    provider.shutdown()


def test_retry_reuses_original_trace_context_instead_of_previous_attempt() -> None:
    provider, _ = make_provider()
    broker = FakeTracingBroker()
    original_trace_id = "1" * 32
    original_span_id = "2" * 16
    original_traceparent = f"00-{original_trace_id}-{original_span_id}-01"
    message = make_message({TRACE_CONTEXT_OPTION: {"traceparent": original_traceparent}})

    with provider.get_tracer("worker-test").start_as_current_span("previous-attempt"):
        broker.enqueue(message)

    assert broker.channel.published[0]["properties"].headers == {
        "traceparent": original_traceparent
    }
    provider.shutdown()


def test_worker_attempt_gets_a_new_trace_linked_to_the_original_producer() -> None:
    provider, exporter = make_provider()
    middleware = TraceContextMiddleware(provider)
    producer_tracer = provider.get_tracer("producer")
    with producer_tracer.start_as_current_span("producer-span") as producer_span:
        producer_context = producer_span.get_span_context()
        traceparent = f"00-{producer_context.trace_id:032x}-{producer_context.span_id:016x}-01"
    message = make_message({TRACE_CONTEXT_OPTION: {"traceparent": traceparent}})

    middleware.before_process_message(None, message)  # type: ignore[arg-type]
    worker_span = trace.get_current_span()
    assert worker_span.get_span_context().is_valid
    assert worker_span.get_span_context().trace_id != producer_context.trace_id
    middleware.after_process_message(None, message, result=None)  # type: ignore[arg-type]
    provider.force_flush()

    finished = exporter.get_finished_spans()
    worker_spans = [
        span for span in finished if span.name == "dramatiq.process discover_source_items"
    ]
    assert len(worker_spans) == 1
    assert worker_spans[0].parent is None
    assert worker_spans[0].links[0].context.trace_id == producer_context.trace_id
    assert worker_spans[0].attributes["app.outcome"] == "success"
    provider.shutdown()


def test_worker_trace_marks_failure_without_exporting_exception_message() -> None:
    provider, exporter = make_provider()
    middleware = TraceContextMiddleware(provider)
    message = make_message()
    failure = RuntimeError("private response payload must not be exported")

    middleware.before_process_message(None, message)  # type: ignore[arg-type]
    middleware.after_process_message(  # type: ignore[arg-type]
        None,
        message,
        exception=failure,
    )
    provider.force_flush()

    worker_span = next(
        span for span in exporter.get_finished_spans() if span.name.startswith("dramatiq.process")
    )
    assert worker_span.attributes["app.outcome"] == "error"
    assert worker_span.attributes["error.type"] == "RuntimeError"
    assert "private response payload" not in str(worker_span.attributes)
    provider.shutdown()


def test_consumer_reads_only_allowlisted_amqp_headers_not_payload_options() -> None:
    provider, _ = make_provider()
    producer_traceparent = f"00-{'3' * 32}-{'4' * 16}-01"
    payload_message = make_message(
        {
            TRACE_CONTEXT_OPTION: {"traceparent": "attacker-controlled"},
            "business_option": "preserved",
        }
    )
    properties = BasicProperties(
        headers={
            "traceparent": producer_traceparent,
            "baggage": "email=private@example.test",
            "authorization": "Bearer secret",
        }
    )
    method = type(
        "DeliveryMethod",
        (),
        {"redelivered": False, "delivery_tag": 17},
    )()
    consumer = _TracingRabbitmqConsumer.__new__(_TracingRabbitmqConsumer)
    consumer.iterator = iter([(method, properties, payload_message.encode())])
    consumer.known_tags = set()
    consumer.logger = logging.getLogger("test.tracing-rabbitmq-consumer")
    consumer._nack = lambda tag: None

    delivered = next(consumer)

    assert delivered is not None
    assert delivered.options[TRACE_CONTEXT_OPTION] == {"traceparent": producer_traceparent}
    assert delivered.options["business_option"] == "preserved"
    assert delivered.args == payload_message.args
    assert consumer.known_tags == {17}
    assert "baggage" not in str(delivered.options)
    assert "authorization" not in str(delivered.options)
    assert "attacker-controlled" not in str(delivered.options)
    provider.shutdown()


def test_tracing_broker_uses_the_amqp_header_aware_consumer() -> None:
    broker = TracingRabbitmqBroker(
        url="amqp://worker:placeholder@rabbit.example.test:5672/eventlink"
    )

    assert broker.consumer_class is _TracingRabbitmqConsumer


def test_worker_shutdown_flushes_and_shuts_down_its_trace_provider(monkeypatch) -> None:
    provider, _ = make_provider()
    middleware = TraceContextMiddleware(provider)
    shutdown_calls = []

    monkeypatch.setattr(
        "opportunity_agent.messaging.tracing_rabbitmq.shutdown_tracing",
        lambda configured_provider: shutdown_calls.append(configured_provider),
    )

    middleware.after_worker_shutdown(None, None)  # type: ignore[arg-type]

    assert shutdown_calls == [provider]
    provider.shutdown()


def test_skipped_delivery_closes_worker_span_as_cancelled() -> None:
    provider, exporter = make_provider()
    middleware = TraceContextMiddleware(provider)
    message = make_message()

    middleware.before_process_message(None, message)  # type: ignore[arg-type]
    middleware.after_skip_message(None, message)  # type: ignore[arg-type]
    provider.force_flush()

    worker_span = next(
        span for span in exporter.get_finished_spans() if span.name.startswith("dramatiq.process")
    )
    assert worker_span.attributes["app.outcome"] == "cancelled"
    provider.shutdown()
