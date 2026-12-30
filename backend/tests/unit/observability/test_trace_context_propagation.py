"""Tests for the explicitly allowlisted W3C trace context propagation contract."""

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from opportunity_agent.observability.tracing import (
    extract_trace_context,
    inject_trace_context,
    validated_trace_context,
)


def test_injection_and_extraction_preserve_trace_context_without_baggage() -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("trace-propagation-tests")

    with tracer.start_as_current_span("producer") as producer_span:
        expected_trace_id = producer_span.get_span_context().trace_id
        carrier: dict[str, str] = {}
        inject_trace_context(carrier)

    assert set(carrier) <= {"traceparent", "tracestate"}
    assert "traceparent" in carrier
    extracted = extract_trace_context(carrier)
    assert extracted is not None
    assert extracted.is_remote is True
    assert extracted.trace_id == expected_trace_id
    provider.shutdown()


def test_validation_discards_unknown_headers_and_oversized_values() -> None:
    carrier = {
        "traceparent": "00-" + "1" * 32 + "-" + "2" * 16 + "-01",
        "tracestate": "vendor=" + "x" * 600,
        "baggage": "email=private@example.test",
        "authorization": "Bearer secret",
    }

    validated = validated_trace_context(carrier)

    assert validated == {"traceparent": carrier["traceparent"]}
    assert "baggage" not in validated
    assert "authorization" not in validated
    assert "email" not in str(validated)
    assert "secret" not in str(validated)


def test_malformed_or_missing_traceparent_is_rejected() -> None:
    assert validated_trace_context(None) == {}
    assert validated_trace_context({"tracestate": "vendor=value"}) == {}
    assert validated_trace_context({"traceparent": "not-a-traceparent"}) == {}
