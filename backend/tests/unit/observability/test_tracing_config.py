"""Tests for privacy-aware OpenTelemetry provider setup and URL sanitization."""

from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from opportunity_agent.configuration import ObservabilitySettings
from opportunity_agent.observability.tracing import (
    build_tracer_provider,
    instrument_fastapi_app,
    sanitize_fastapi_request,
    sanitize_httpx_request,
    sanitize_url_for_trace,
)


class RecordingSpan:
    """Small span test double that records only attributes written by our hooks."""

    def __init__(self) -> None:
        self.attributes: dict[str, object] = {}

    def is_recording(self) -> bool:
        return True

    def set_attribute(self, key: str, value: object) -> None:
        self.attributes[key] = value


def test_provider_records_spans_with_service_resource_attributes() -> None:
    exporter = InMemorySpanExporter()
    provider = build_tracer_provider(
        service_name="opportunity-agent-worker",
        settings=ObservabilitySettings(deployment_environment="test"),
        span_exporter=exporter,
    )

    with provider.get_tracer("test-suite").start_as_current_span("worker-test") as span:
        span.set_attribute("app.outcome", "success")
    provider.force_flush()

    spans = exporter.get_finished_spans()
    assert len(spans) == 1
    assert spans[0].name == "worker-test"
    assert spans[0].attributes["app.outcome"] == "success"
    assert spans[0].resource.attributes["service.name"] == "opportunity-agent-worker"
    assert spans[0].resource.attributes["service.version"] == "0.1.0"
    assert spans[0].resource.attributes["deployment.environment.name"] == "test"
    provider.shutdown()


def test_provider_uses_always_on_sampling_for_collector_tail_sampling() -> None:
    provider = build_tracer_provider(service_name="opportunity-agent-api")
    tracer = provider.get_tracer("test-suite")

    with tracer.start_as_current_span("tail-sampled-upstream") as span:
        assert span.is_recording() is True
    provider.shutdown()


def test_url_sanitizer_removes_credentials_query_and_fragment() -> None:
    sanitized = sanitize_url_for_trace(
        "https://alice:private@example.test:8443/search?api_key=secret#fragment"
    )

    assert sanitized == "https://example.test:8443/search"
    assert "alice" not in sanitized
    assert "private" not in sanitized
    assert "api_key" not in sanitized
    assert "secret" not in sanitized


def test_httpx_hook_overwrites_automatically_captured_url_with_safe_value() -> None:
    span = RecordingSpan()
    request = SimpleNamespace(
        url=httpx.URL("https://alice:private@example.test/search?token=secret")
    )

    sanitize_httpx_request(span, request)

    assert span.attributes["url.full"] == "https://example.test/search"
    assert span.attributes["url.query"] == ""
    assert "secret" not in str(span.attributes)


def test_fastapi_hook_never_exports_inbound_query_values() -> None:
    span = RecordingSpan()
    scope = {
        "scheme": "https",
        "server": ("api.example.test", 443),
        "path": "/api/v1/search",
        "query_string": b"token=private&email=person%40example.test",
    }

    sanitize_fastapi_request(span, scope)

    assert span.attributes["url.full"] == "https://api.example.test/api/v1/search"
    assert span.attributes["url.query"] == ""
    assert "private" not in str(span.attributes)
    assert "person" not in str(span.attributes)


@pytest.mark.asyncio
async def test_fastapi_instrumentation_exports_sanitized_server_span() -> None:
    exporter = InMemorySpanExporter()
    provider = build_tracer_provider(
        service_name="opportunity-agent-api",
        settings=ObservabilitySettings(deployment_environment="test"),
        span_exporter=exporter,
    )
    app = FastAPI()

    @app.get("/trace-check")
    async def trace_check() -> dict[str, bool]:
        return {"ok": True}

    instrument_fastapi_app(app, provider)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.get("/trace-check?token=private-value")

    assert response.status_code == 200
    provider.force_flush()
    server_spans = [span for span in exporter.get_finished_spans() if span.kind.name == "SERVER"]
    assert len(server_spans) == 1
    attributes = server_spans[0].attributes
    assert attributes["url.full"] == "http://testserver/trace-check"
    assert attributes["url.query"] == ""
    assert "private-value" not in str(attributes)
    provider.shutdown()


def test_shutdown_flushes_the_provider_before_releasing_it() -> None:
    from opportunity_agent.observability.tracing import shutdown_tracing

    exporter = InMemorySpanExporter()
    provider = build_tracer_provider(
        service_name="opportunity-agent-shutdown-test",
        span_exporter=exporter,
    )
    with provider.get_tracer("shutdown-tests").start_as_current_span("final-span"):
        pass

    shutdown_tracing(provider)

    assert len(exporter.get_finished_spans()) == 1
