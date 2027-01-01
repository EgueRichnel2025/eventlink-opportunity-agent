"""Periodic health and discovery intervals for the standalone scheduler."""

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class SourceAutomationSettings(BaseSettings):
    """Bounded periodic source-maintenance settings loaded from SOURCE_AUTOMATION_*."""

    model_config = SettingsConfigDict(env_prefix="SOURCE_AUTOMATION_", extra="ignore")

    health_interval_seconds: int = Field(default=3600, ge=60, le=86400)
    discovery_interval_seconds: int = Field(default=1800, ge=60, le=86400)
    jobicy_discovery_interval_seconds: int = Field(default=3600, ge=3600, le=86400)
    jobicy_discovery_initial_delay_seconds: int = Field(default=3600, ge=3600, le=86400)
    jobicy_status_interval_seconds: int = Field(default=3600, ge=3600, le=86400)
    jobicy_status_initial_delay_seconds: int = Field(default=3600, ge=3600, le=86400)
    remote_ok_discovery_interval_seconds: int = Field(default=3600, ge=3600, le=86400)
    remote_ok_discovery_initial_delay_seconds: int = Field(default=3660, ge=3600, le=86400)
    himalayas_discovery_interval_seconds: int = Field(default=14400, ge=3600, le=86400)
    himalayas_discovery_initial_delay_seconds: int = Field(default=300, ge=1, le=3600)
    himalayas_status_interval_seconds: int = Field(default=3600, ge=1800, le=86400)
    himalayas_status_initial_delay_seconds: int = Field(default=900, ge=60, le=86400)
    initial_discovery_delay_seconds: int = Field(default=60, ge=1, le=3600)
    discovery_purpose: str = "opportunity_discovery"
    discovery_limit: int = Field(default=25, ge=1, le=100)
    misfire_grace_seconds: int = Field(default=120, ge=1, le=3600)
    match_resolution_interval_seconds: int | None = Field(default=None, ge=60, le=86400)
    match_resolution_limit: int = Field(default=50, ge=1, le=100)
    match_resolution_acquisition_interval_seconds: int | None = Field(default=None, ge=60, le=86400)
    match_resolution_acquisition_limit: int = Field(default=10, ge=1, le=100)

    @field_validator(
        "match_resolution_interval_seconds",
        "match_resolution_acquisition_interval_seconds",
        mode="before",
    )
    @classmethod
    def normalize_empty_optional_intervals(cls, value: object) -> object:
        """Treat an empty Compose environment value as a disabled optional schedule."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("discovery_purpose")
    @classmethod
    def require_explicit_purpose(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized or normalized == "*":
            raise ValueError("Discovery purpose must be explicit and cannot be a wildcard.")
        return normalized


__all__ = ["SourceAutomationSettings"]
