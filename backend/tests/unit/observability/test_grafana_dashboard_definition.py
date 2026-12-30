"""Structural contract tests for the provisioned operations dashboard."""

import json
from pathlib import Path


def _dashboard() -> dict[str, object]:
    repository_root = Path(__file__).resolve().parents[4]
    dashboard_path = (
        repository_root
        / "infrastructure"
        / "observability"
        / "grafana"
        / "dashboards"
        / "opportunity-agent-overview.json"
    )
    value = json.loads(dashboard_path.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


def test_operations_dashboard_has_unique_panels_and_expected_data_source() -> None:
    dashboard = _dashboard()
    panels = dashboard.get("panels")
    assert isinstance(panels, list)
    assert len(panels) == 13

    panel_ids = [panel["id"] for panel in panels]
    assert len(panel_ids) == len(set(panel_ids))
    assert all(panel["datasource"]["uid"] == "opportunity-agent-prometheus" for panel in panels)

    titles = {panel["title"] for panel in panels}
    assert {
        "API requests / second",
        "API p95 latency",
        "API 5xx ratio",
        "Live worker processes",
        "Live scheduler processes",
        "Oldest queued job",
        "Job runs by type and status",
        "RabbitMQ ready / unacked",
        "RabbitMQ consumers",
        "PostgreSQL API pool utilization",
        "Monitoring database availability",
    } <= titles


def test_operations_dashboard_is_read_only_and_refreshes_periodically() -> None:
    dashboard = _dashboard()
    assert dashboard["uid"] == "opportunity-agent-overview"
    assert dashboard["editable"] is False
    assert dashboard["refresh"] == "30s"
    assert dashboard["time"] == {"from": "now-6h", "to": "now"}


def test_dashboard_queries_are_local_prometheus_metrics_only() -> None:
    dashboard = _dashboard()
    panels = dashboard["panels"]
    for panel in panels:
        for target in panel["targets"]:
            expression = target["expr"]
            assert isinstance(expression, str)
            assert "http://" not in expression
            assert "https://" not in expression
