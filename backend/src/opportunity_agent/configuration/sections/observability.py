"""Bounded OpenTelemetry trace-export configuration for application processes."""

from urllib.parse import urlsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ObservabilitySettings(BaseSettings):
    """OpenTelemetry OTLP endpoint and bounded batch-processor controls."""

    model_config = SettingsConfigDict(env_prefix="OBSERVABILITY_", extra="ignore")

    otlp_endpoint: str | None = None
    deployment_environment: str = Field(default="development", min_length=1, max_length=64)
    export_timeout_millis: int = Field(default=5_000, ge=100, le=30_000)
    batch_schedule_delay_millis: int = Field(default=5_000, ge=100, le=60_000)
    batch_max_queue_size: int = Field(default=2_048, ge=64, le=20_000)
    batch_max_export_batch_size: int = Field(default=512, ge=1, le=2_000)

    @field_validator("otlp_endpoint")
    @classmethod
    def validate_otlp_endpoint(cls, value: str | None) -> str | None:
        """Accept only explicit HTTP(S) collector endpoints without embedded credentials."""
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            return None
        parsed = urlsplit(normalized)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("OTLP endpoint must be an absolute http:// or https:// URL.")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("OTLP endpoint must not contain embedded credentials.")
        if parsed.query or parsed.fragment:
            raise ValueError("OTLP endpoint must not contain a query or fragment.")
        return normalized.rstrip("/")

    @property
    def is_export_configured(self) -> bool:
        """Whether traces should be exported to an explicitly configured collector."""
        return self.otlp_endpoint is not None

    @property
    def traces_endpoint(self) -> str | None:
        """Return the OTLP/HTTP traces endpoint while preserving any path prefix."""
        if self.otlp_endpoint is None:
            return None
        return f"{self.otlp_endpoint}/v1/traces"


__all__ = ["ObservabilitySettings"]
