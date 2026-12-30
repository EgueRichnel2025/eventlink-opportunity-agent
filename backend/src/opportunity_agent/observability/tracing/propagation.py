"""Strict W3C Trace Context helpers; Baggage is intentionally not propagated."""

from collections.abc import Mapping

from opentelemetry.context import Context
from opentelemetry.trace import SpanContext, get_current_span
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

_TRACE_CONTEXT_PROPAGATOR = TraceContextTextMapPropagator()
_ALLOWED_TRACE_HEADERS = frozenset({"traceparent", "tracestate"})


def inject_trace_context(carrier: dict[str, str], context: Context | None = None) -> None:
    """Inject only W3C traceparent/tracestate fields into a caller-owned carrier."""
    temporary: dict[str, str] = {}
    _TRACE_CONTEXT_PROPAGATOR.inject(temporary, context=context)
    for key, value in temporary.items():
        normalized_key = key.lower()
        if normalized_key not in _ALLOWED_TRACE_HEADERS:
            continue
        max_length = 55 if normalized_key == "traceparent" else 512
        if value and len(value) <= max_length:
            carrier[normalized_key] = value


def validated_trace_context(carrier: Mapping[str, object] | None) -> dict[str, str]:
    """Copy only bounded W3C fields, rejecting arbitrary headers and malformed shapes."""
    if carrier is None:
        return {}
    result: dict[str, str] = {}
    for key in _ALLOWED_TRACE_HEADERS:
        value = carrier.get(key)
        if not isinstance(value, str):
            continue
        max_length = 55 if key == "traceparent" else 512
        if value and len(value) <= max_length:
            result[key] = value
    if "traceparent" not in result:
        return {}
    extracted = _TRACE_CONTEXT_PROPAGATOR.extract(result, context=Context())
    span_context = get_current_span(extracted).get_span_context()
    if not span_context.is_valid:
        return {}
    return result


def extract_trace_context(carrier: Mapping[str, object] | None) -> SpanContext | None:
    """Extract a validated remote span context without making it the worker's parent."""
    safe_carrier = validated_trace_context(carrier)
    if not safe_carrier:
        return None
    extracted = _TRACE_CONTEXT_PROPAGATOR.extract(safe_carrier, context=Context())
    span_context = get_current_span(extracted).get_span_context()
    return span_context if span_context.is_valid and span_context.is_remote else None


__all__ = ["extract_trace_context", "inject_trace_context", "validated_trace_context"]
