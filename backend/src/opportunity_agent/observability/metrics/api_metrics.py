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
    job_runs: Gauge
    job_backlog_oldest_age_seconds: Gauge
    job_attempts: Gauge
    job_average_duration_seconds: Gauge
    job_execution_events: Gauge
    job_history_database_available: Gauge
    process_heartbeat_active: Gauge
    process_heartbeat_oldest_age_seconds: Gauge
    process_heartbeat_database_available: Gauge
    postgres_pool_connections: Gauge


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
    job_runs = Gauge(
        "opportunity_agent_job_runs",
        "Current durable job runs grouped by bounded job type and status.",
        labelnames=("job_type", "status"),
        registry=registry,
    )
    job_backlog_oldest_age_seconds = Gauge(
        "opportunity_agent_job_backlog_oldest_age_seconds",
        "Age of the oldest queued or waiting job, grouped by job type.",
        labelnames=("job_type",),
        registry=registry,
    )
    job_attempts = Gauge(
        "opportunity_agent_job_attempts",
        "Total worker attempts recorded across durable jobs by job type.",
        labelnames=("job_type",),
        registry=registry,
    )
    job_average_duration_seconds = Gauge(
        "opportunity_agent_job_average_duration_seconds",
        "Average completed job duration from durable start/end timestamps.",
        labelnames=("job_type",),
        registry=registry,
    )
    job_execution_events = Gauge(
        "opportunity_agent_job_execution_events",
        "Retained immutable execution events grouped by type and event.",
        labelnames=("job_type", "event_type"),
        registry=registry,
    )
    job_history_database_available = Gauge(
        "opportunity_agent_job_history_database_available",
        "Whether the API can query durable Job History in PostgreSQL.",
        registry=registry,
    )
    process_heartbeat_active = Gauge(
        "opportunity_agent_process_heartbeats",
        "Number of worker or scheduler processes with a fresh database heartbeat.",
        labelnames=("role",),
        registry=registry,
    )
    process_heartbeat_oldest_age_seconds = Gauge(
        "opportunity_agent_process_heartbeat_oldest_age_seconds",
        "Age of the oldest fresh process heartbeat grouped by process role.",
        labelnames=("role",),
        registry=registry,
    )
    process_heartbeat_database_available = Gauge(
        "opportunity_agent_process_heartbeat_database_available",
        "Whether the API can query worker and scheduler process heartbeats.",
        registry=registry,
    )
    postgres_pool_connections = Gauge(
        "opportunity_agent_postgres_pool_connections",
        "Current API SQLAlchemy connection-pool counts.",
        labelnames=("state",),
        registry=registry,
    )
    return ApiMetrics(
        registry=registry,
        requests_total=requests_total,
        request_duration_seconds=request_duration_seconds,
        requests_in_progress=requests_in_progress,
        job_runs=job_runs,
        job_backlog_oldest_age_seconds=job_backlog_oldest_age_seconds,
        job_attempts=job_attempts,
        job_average_duration_seconds=job_average_duration_seconds,
        job_execution_events=job_execution_events,
        job_history_database_available=job_history_database_available,
        process_heartbeat_active=process_heartbeat_active,
        process_heartbeat_oldest_age_seconds=process_heartbeat_oldest_age_seconds,
        process_heartbeat_database_available=process_heartbeat_database_available,
        postgres_pool_connections=postgres_pool_connections,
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
    "normalize_job_type",
    "route_template",
]


_SUPPORTED_JOB_TYPES = frozenset(
    {
        "source_health_check",
        "source_discovery",
        "match_resolution_reevaluation",
        "match_resolution_evidence_acquisition",
    }
)


def normalize_job_type(job_type: str) -> str:
    """Keep job-type metric labels to the finite set emitted by current worker actors."""
    return job_type if job_type in _SUPPORTED_JOB_TYPES else "other"
