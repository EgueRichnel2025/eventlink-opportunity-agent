"""Provider setup and privacy-aware automatic tracing instrumentation."""

from collections.abc import Callable, Mapping
from importlib import import_module
from threading import RLock
from typing import TYPE_CHECKING, cast
from urllib.parse import urlsplit, urlunsplit

from opentelemetry import propagate, trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from opportunity_agent.configuration import ObservabilitySettings

if TYPE_CHECKING:
    from fastapi import FastAPI

_SERVICE_VERSION = "0.1.0"
_provider_lock = RLock()
_global_provider: TracerProvider | None = None
_httpx_instrumented = False
_sqlalchemy_instrumented = False


def sanitize_url_for_trace(value: str) -> str:
    """Remove URL credentials, query strings and fragments before adding span attributes."""
    parsed = urlsplit(value)
    hostname = parsed.hostname or ""
    if parsed.port is not None:
        hostname = f"{hostname}:{parsed.port}"
    return urlunsplit((parsed.scheme, hostname, parsed.path, "", ""))


def sanitize_httpx_request(span: object, request: object) -> None:
    """Replace automatically captured HTTPX URL attributes with a query-free value."""
    if not getattr(span, "is_recording", lambda: False)():
        return
    url = getattr(request, "url", None)
    if url is None:
        return
    safe_url = sanitize_url_for_trace(str(url))
    setter = getattr(span, "set_attribute", None)
    if callable(setter):
        setter("url.full", safe_url)
        setter("url.query", "")
        setter("http.url", safe_url)
        setter("http.target", urlsplit(safe_url).path or "/")
        setter("net.peer.ip", "<redacted>")


def sanitize_fastapi_request(span: object, scope: Mapping[str, object]) -> None:
    """Remove query strings and URL userinfo from incoming FastAPI server spans."""
    if not getattr(span, "is_recording", lambda: False)():
        return
    scheme = scope.get("scheme")
    server = scope.get("server")
    path = scope.get("path")
    if not isinstance(scheme, str) or not isinstance(path, str):
        return
    hostname = ""
    if isinstance(server, (list, tuple)) and server and isinstance(server[0], str):
        hostname = server[0]
    safe_url = sanitize_url_for_trace(f"{scheme}://{hostname}{path}")
    setter = getattr(span, "set_attribute", None)
    if callable(setter):
        setter("url.full", safe_url)
        setter("url.query", "")
        setter("http.url", safe_url)
        setter("http.target", urlsplit(safe_url).path or "/")
        setter("net.peer.ip", "<redacted>")


def _create_otlp_span_exporter(settings: ObservabilitySettings) -> SpanExporter:
    """Load the optional OTLP/HTTP exporter without importing its namespace at startup."""
    if settings.traces_endpoint is None:
        raise ValueError("An OTLP traces endpoint is required to create the exporter.")
    exporter_module = import_module("opentelemetry.exporter.otlp.proto.http.trace_exporter")
    exporter_factory = cast(Callable[..., SpanExporter], exporter_module.OTLPSpanExporter)
    return exporter_factory(
        endpoint=settings.traces_endpoint,
        timeout=settings.export_timeout_millis / 1_000,
    )


def build_tracer_provider(
    *,
    service_name: str,
    settings: ObservabilitySettings | None = None,
    span_exporter: SpanExporter | None = None,
) -> TracerProvider:
    """Create a bounded SDK provider; tail sampling remains the Collector's responsibility."""
    configuration = settings or ObservabilitySettings()
    resource = Resource.create(
        {
            "service.name": service_name,
            "service.version": _SERVICE_VERSION,
            "deployment.environment.name": configuration.deployment_environment,
        }
    )
    provider = TracerProvider(resource=resource, sampler=ALWAYS_ON)
    exporter = span_exporter
    if exporter is None and configuration.traces_endpoint is not None:
        exporter = _create_otlp_span_exporter(configuration)
    if exporter is not None:
        provider.add_span_processor(
            BatchSpanProcessor(
                exporter,
                max_queue_size=configuration.batch_max_queue_size,
                schedule_delay_millis=configuration.batch_schedule_delay_millis,
                max_export_batch_size=configuration.batch_max_export_batch_size,
                export_timeout_millis=configuration.export_timeout_millis,
            )
        )
    return provider


def configure_tracing(
    *,
    service_name: str,
    settings: ObservabilitySettings | None = None,
) -> TracerProvider:
    """Configure one provider and the shared W3C Trace Context propagator per process."""
    global _global_provider, _httpx_instrumented, _sqlalchemy_instrumented
    with _provider_lock:
        if _global_provider is not None:
            return _global_provider
        provider = build_tracer_provider(service_name=service_name, settings=settings)
        trace.set_tracer_provider(provider)
        propagate.set_global_textmap(TraceContextTextMapPropagator())
        if not _httpx_instrumented:
            HTTPXClientInstrumentor().instrument(
                tracer_provider=provider,
                request_hook=sanitize_httpx_request,
            )
            _httpx_instrumented = True
        if not _sqlalchemy_instrumented:
            SQLAlchemyInstrumentor().instrument(  # pyright: ignore[reportUnknownMemberType]
                tracer_provider=provider,
            )
            _sqlalchemy_instrumented = True
        _global_provider = provider
        return provider


def instrument_fastapi_app(app: FastAPI, provider: TracerProvider) -> None:
    """Instrument one FastAPI instance while excluding health and scrape traffic."""
    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=provider,
        server_request_hook=sanitize_fastapi_request,
        excluded_urls=r"^/(health/live|health/ready|metrics)$",
    )


def shutdown_tracing(provider: TracerProvider) -> None:
    """Flush bounded span batches during orderly process shutdown."""
    provider.force_flush(timeout_millis=5_000)
    provider.shutdown()


__all__ = [
    "build_tracer_provider",
    "configure_tracing",
    "instrument_fastapi_app",
    "sanitize_fastapi_request",
    "sanitize_httpx_request",
    "sanitize_url_for_trace",
    "shutdown_tracing",
]
