"""Tests for bounded Prometheus metric labels at the API boundary."""

from types import SimpleNamespace

from opportunity_agent.observability.metrics import (
    create_api_metrics,
    http_status_class,
    normalize_http_method,
    normalize_job_type,
    route_template,
)


def test_api_metrics_use_an_isolated_registry_and_expected_series() -> None:
    metrics = create_api_metrics()

    metrics.requests_total.labels(method="GET", route="/health/live", status_class="2xx").inc()
    metrics.request_duration_seconds.labels(method="GET", route="/health/live").observe(0.025)
    metrics.requests_in_progress.labels(method="GET").inc()

    assert (
        metrics.registry.get_sample_value(
            "opportunity_agent_api_http_requests_total",
            {"method": "GET", "route": "/health/live", "status_class": "2xx"},
        )
        == 1.0
    )
    assert (
        metrics.registry.get_sample_value(
            "opportunity_agent_api_http_requests_in_progress",
            {"method": "GET"},
        )
        == 1.0
    )
    assert (
        metrics.registry.get_sample_value(
            "opportunity_agent_api_http_request_duration_seconds_count",
            {"method": "GET", "route": "/health/live"},
        )
        == 1.0
    )


def test_http_method_and_status_labels_are_bounded() -> None:
    assert normalize_http_method("get") == "GET"
    assert normalize_http_method("BREW") == "OTHER"
    assert http_status_class(200) == "2xx"
    assert http_status_class(503) == "5xx"
    assert http_status_class(99) == "unknown"


def test_route_label_uses_template_not_path_parameters() -> None:
    route = SimpleNamespace(path="/api/v1/opportunities/{opportunity_id}")

    assert route_template({"route": route}) == "/api/v1/opportunities/{opportunity_id}"
    assert route_template({"path": "/api/v1/opportunities/private-id"}) == "unmatched"


def test_job_type_metric_labels_are_limited_to_known_actor_types() -> None:
    assert normalize_job_type("source_discovery") == "source_discovery"
    assert normalize_job_type("untrusted-runtime-value") == "other"
