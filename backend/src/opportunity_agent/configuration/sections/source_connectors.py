"""Operator-owned configuration for fixed RSS/Atom and Grants.gov source endpoints."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from opportunity_agent.application.ports.connectors.source_connector import SourceConnector
from opportunity_agent.connectors.static_source_connector_registry import (
    StaticSourceConnectorRegistry,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.eu_funding_tenders_api_connector import (
    EUFundingTendersApiConnector,
)
from opportunity_agent.integrations.grants_gov_api_connector import GrantsGovApiConnector
from opportunity_agent.integrations.rss_feed_connector import RssFeedConnector


class RssFeedSourceSettings(BaseModel):
    """One feed URL bound to an already-governed source identifier."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    feed_url: SecretStr
    content_type: str = "application/rss+xml"
    request_timeout_seconds: float = 8.0
    max_feed_bytes: int = 2 * 1024 * 1024

    @field_validator("feed_url")
    @classmethod
    def require_trusted_https_url(cls, value: SecretStr) -> SecretStr:
        """Validate endpoint security before any HTTP client is constructed."""
        RssFeedConnector.validate_feed_url(value.get_secret_value(), allow_insecure_http=False)
        return value

    @field_validator("content_type")
    @classmethod
    def normalize_supported_content_type(cls, value: str) -> str:
        """Match the exact MIME values supported by the RSS/Atom adapter."""
        normalized = value.strip().lower()
        if normalized not in {
            "application/rss+xml",
            "application/atom+xml",
            "application/xml",
            "text/xml",
        }:
            raise ValueError("Unsupported feed MIME type.")
        return normalized

    @field_validator("request_timeout_seconds")
    @classmethod
    def validate_request_timeout(cls, value: float) -> float:
        if not 0 < value <= 30:
            raise ValueError("Connector timeout must be between 0 and 30 seconds.")
        return value

    @field_validator("max_feed_bytes")
    @classmethod
    def validate_feed_size_limit(cls, value: int) -> int:
        if not 1024 <= value <= 10 * 1024 * 1024:
            raise ValueError("Feed response limit must be between 1 KiB and 10 MiB.")
        return value


class GrantsGovApiSourceSettings(BaseModel):
    """Bind the public Grants.gov API adapter to one reviewed source record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=10, ge=1, le=50)
    request_timeout_seconds: float = Field(default=12.0, gt=0, le=30)


class EUFundingTendersApiSourceSettings(BaseModel):
    """Bind the European Commission public Search API to a reviewed source record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    max_results_per_discovery: int = Field(default=25, ge=1, le=100)
    request_timeout_seconds: float = Field(default=15.0, gt=0, le=30)


class SourceConnectorSettings(BaseSettings):
    """Load the explicit adapter allowlist from SOURCE_CONNECTOR_* variables.

    RSS endpoints use SOURCE_CONNECTOR_RSS_FEEDS (JSON array); Grants.gov uses
    SOURCE_CONNECTOR_GRANTS_GOV; EU Funding & Tenders uses
    SOURCE_CONNECTOR_EU_FUNDING_TENDERS. Connector endpoints are fixed in code.
    """

    model_config = SettingsConfigDict(
        env_prefix="SOURCE_CONNECTOR_",
        extra="ignore",
    )

    rss_feeds: tuple[RssFeedSourceSettings, ...] = ()
    grants_gov: GrantsGovApiSourceSettings | None = None
    eu_funding_tenders: EUFundingTendersApiSourceSettings | None = None

    @model_validator(mode="after")
    def require_unique_source_ids(self) -> SourceConnectorSettings:
        """Reject ambiguous source bindings across all configured connector types."""
        source_ids = [feed.source_id for feed in self.rss_feeds]
        if self.grants_gov is not None:
            source_ids.append(self.grants_gov.source_id)
        if self.eu_funding_tenders is not None:
            source_ids.append(self.eu_funding_tenders.source_id)
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("A source may have only one configured connector.")
        return self

    @property
    def catalog_source_ids(self) -> tuple[UUID, ...]:
        """Return configured official JSON API sources eligible for catalog policy checks."""
        source_ids: list[UUID] = []
        if self.grants_gov is not None:
            source_ids.append(self.grants_gov.source_id)
        if self.eu_funding_tenders is not None:
            source_ids.append(self.eu_funding_tenders.source_id)
        return tuple(source_ids)

    def create_registry(self, *, source_id: UUID | None = None) -> StaticSourceConnectorRegistry:
        """Construct only operator-configured adapters, optionally for one source ID."""
        feeds = self.rss_feeds
        if source_id is not None:
            feeds = tuple(feed for feed in feeds if feed.source_id == source_id)

        connectors: list[SourceConnector] = [
            RssFeedConnector(
                source_id=EntityId(feed.source_id),
                feed_url=feed.feed_url.get_secret_value(),
                content_type=feed.content_type,
                request_timeout_seconds=feed.request_timeout_seconds,
                max_feed_bytes=feed.max_feed_bytes,
            )
            for feed in feeds
        ]
        grants_gov = self.grants_gov
        if grants_gov is not None and (source_id is None or grants_gov.source_id == source_id):
            connectors.append(
                GrantsGovApiConnector(
                    source_id=EntityId(grants_gov.source_id),
                    max_results_per_discovery=grants_gov.max_results_per_discovery,
                    request_timeout_seconds=grants_gov.request_timeout_seconds,
                )
            )
        eu_funding_tenders = self.eu_funding_tenders
        if eu_funding_tenders is not None and (
            source_id is None or eu_funding_tenders.source_id == source_id
        ):
            connectors.append(
                EUFundingTendersApiConnector(
                    source_id=EntityId(eu_funding_tenders.source_id),
                    max_results_per_discovery=eu_funding_tenders.max_results_per_discovery,
                    request_timeout_seconds=eu_funding_tenders.request_timeout_seconds,
                )
            )
        return StaticSourceConnectorRegistry(connectors)


__all__ = [
    "EUFundingTendersApiSourceSettings",
    "GrantsGovApiSourceSettings",
    "RssFeedSourceSettings",
    "SourceConnectorSettings",
]
