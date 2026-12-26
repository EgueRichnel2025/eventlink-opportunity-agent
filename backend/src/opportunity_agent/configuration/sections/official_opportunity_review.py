"""Trusted source-ID and hostname allowlist for official opportunity page reviews."""

import ipaddress
import re
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class OfficialOpportunityProviderSettings(BaseModel):
    """Bind one pre-registered official source to one exact HTTPS hostname."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    hostname: str

    @field_validator("hostname")
    @classmethod
    def normalize_public_hostname(cls, value: str) -> str:
        normalized = value.strip().lower().rstrip(".")
        if not normalized or any(character in normalized for character in "/:@*?#"):
            raise ValueError(
                "Official provider hostname must be an exact hostname without URL parts."
            )
        try:
            parsed = urlsplit(f"https://{normalized}")
            hostname = parsed.hostname
            port = parsed.port
        except ValueError as error:
            raise ValueError("Official provider hostname is malformed.") from error
        try:
            ipaddress.ip_address(normalized)
        except ValueError:
            pass
        else:
            raise ValueError(
                "Official provider hostname must be a DNS hostname, not an IP address."
            )
        labels = normalized.split(".")
        if (
            hostname != normalized
            or port is not None
            or len(labels) < 2
            or any(
                not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels
            )
            or normalized.endswith((".localhost", ".local", ".internal"))
        ):
            raise ValueError("Official provider hostname must be one exact public DNS hostname.")
        return normalized


class OfficialOpportunityReviewSettings(BaseSettings):
    """Operator-controlled provider allowlist loaded from OFFICIAL_OPPORTUNITY_* JSON."""

    model_config = SettingsConfigDict(
        env_prefix="OFFICIAL_OPPORTUNITY_",
        extra="ignore",
    )

    providers: tuple[OfficialOpportunityProviderSettings, ...] = ()

    @model_validator(mode="after")
    def require_unique_provider_bindings(self) -> OfficialOpportunityReviewSettings:
        source_ids = [provider.source_id for provider in self.providers]
        hostnames = [provider.hostname for provider in self.providers]
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("An official source ID may have only one hostname binding.")
        if len(hostnames) != len(set(hostnames)):
            raise ValueError("An official hostname may be bound to only one source ID.")
        return self

    def resolve_hostname(self, hostname: str) -> OfficialOpportunityProviderSettings | None:
        """Return only the exact hostname binding from trusted deployment config."""
        normalized = hostname.strip().lower().rstrip(".")
        return next(
            (provider for provider in self.providers if provider.hostname == normalized),
            None,
        )


__all__ = ["OfficialOpportunityProviderSettings", "OfficialOpportunityReviewSettings"]
