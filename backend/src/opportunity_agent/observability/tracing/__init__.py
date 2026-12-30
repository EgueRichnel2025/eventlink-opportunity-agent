"""OpenTelemetry tracing, privacy filters and W3C propagation helpers."""

from .propagation import extract_trace_context, inject_trace_context, validated_trace_context
from .tracing_config import (
    build_tracer_provider,
    configure_tracing,
    instrument_fastapi_app,
    sanitize_fastapi_request,
    sanitize_httpx_request,
    sanitize_url_for_trace,
    shutdown_tracing,
)

__all__ = [
    "build_tracer_provider",
    "configure_tracing",
    "extract_trace_context",
    "inject_trace_context",
    "instrument_fastapi_app",
    "sanitize_fastapi_request",
    "sanitize_httpx_request",
    "sanitize_url_for_trace",
    "shutdown_tracing",
    "validated_trace_context",
]
