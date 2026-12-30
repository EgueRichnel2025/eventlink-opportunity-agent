"""Tests for safe, bounded OpenTelemetry export configuration."""

import pytest
from pydantic import ValidationError

from opportunity_agent.configuration import ObservabilitySettings


def test_otlp_export_is_disabled_without_a_collector_endpoint() -> None:
    settings = ObservabilitySettings(otlp_endpoint=None)

    assert settings.is_export_configured is False
    assert settings.traces_endpoint is None
    assert settings.export_timeout_millis == 5_000
    assert settings.batch_max_queue_size == 2_048


def test_otlp_endpoint_normalizes_trailing_slashes_and_builds_trace_path() -> None:
    settings = ObservabilitySettings(otlp_endpoint="http://otel-collector:4318/")

    assert settings.otlp_endpoint == "http://otel-collector:4318"
    assert settings.traces_endpoint == "http://otel-collector:4318/v1/traces"
    assert settings.is_export_configured is True


def test_otlp_path_prefix_is_preserved() -> None:
    settings = ObservabilitySettings(otlp_endpoint="https://telemetry.example.test/otel")

    assert settings.traces_endpoint == "https://telemetry.example.test/otel/v1/traces"


@pytest.mark.parametrize(
    "endpoint",
    [
        "otel-collector:4318",
        "ftp://otel-collector:4318",
        "http://user:password@otel-collector:4318",
        "http://otel-collector:4318?token=unsafe",
        "http://otel-collector:4318#fragment",
    ],
)
def test_invalid_or_credential_bearing_otlp_endpoints_are_rejected(endpoint: str) -> None:
    with pytest.raises(ValidationError):
        ObservabilitySettings(otlp_endpoint=endpoint)


def test_otlp_batch_and_timeout_settings_are_bounded() -> None:
    with pytest.raises(ValidationError):
        ObservabilitySettings(batch_max_queue_size=20_001)
    with pytest.raises(ValidationError):
        ObservabilitySettings(batch_max_export_batch_size=0)
    with pytest.raises(ValidationError):
        ObservabilitySettings(export_timeout_millis=30_001)
