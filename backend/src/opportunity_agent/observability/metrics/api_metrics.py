"""Low-cardinality Prometheus metrics for the HTTP API boundary."""

from collections.abc import Mapping
from dataclasses import dataclass

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

_ALLOWED_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"})


@dataclass(frozen=True, slots=True)
class ApiMetrics:
    """Metric instruments and their isolated registry for one API process."""

    registry: CollectorRegistry
    requests_total: Counter
    request_duration_seconds: Histogram
    requests_in_progress: Gauge


def create_api_metrics() -> ApiMetrics:
    """Create an isolated metric registry suitable for one API application instance."""
    registry = CollectorRegistry(auto_describe=True)
    requests_total = Counter(
        "opportunity_agent_api_http_requests_total",
        "Total HTTP requests handled by the API.",
        labelnames=("method", "route", "status_class"),
        registry=registry,
    )
    request_duration_seconds = Histogram(
        "opportunity_agent_api_http_request_duration_seconds",
        "HTTP request duration in seconds.",
        labelnames=("method", "route"),
        registry=registry,
    )
    requests_in_progress = Gauge(
        "opportunity_agent_api_http_requests_in_progress",
        "HTTP requests currently being handled by the API.",
        labelnames=("method",),
        registry=registry,
    )
    return ApiMetrics(
        registry=registry,
        requests_total=requests_total,
        request_duration_seconds=request_duration_seconds,
        requests_in_progress=requests_in_progress,
    )


def normalize_http_method(method: str) -> str:
    """Bound the method label so arbitrary request methods cannot create new series."""
    normalized = method.upper()
    return normalized if normalized in _ALLOWED_METHODS else "OTHER"


def route_template(scope: Mapping[str, object]) -> str:
    """Return the matched route template, never the raw request path or query string."""
    route = scope.get("route")
    path = getattr(route, "path", None)
    return path if isinstance(path, str) and path else "unmatched"


def http_status_class(status_code: int) -> str:
    """Reduce an HTTP status code to its bounded class label."""
    if type(status_code) is not int or not 100 <= status_code <= 599:
        return "unknown"
    return f"{status_code // 100}xx"


__all__ = [
    "ApiMetrics",
    "create_api_metrics",
    "http_status_class",
    "normalize_http_method",
    "route_template",
]
