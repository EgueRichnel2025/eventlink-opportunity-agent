"""Operator-owned configuration for governed external Web search providers."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from opportunity_agent.application.ports.web_search_provider import WebSearchProvider
from opportunity_agent.connectors.search.tavily_search_provider import TavilySearchProvider
from opportunity_agent.connectors.search.x_recent_search_provider import XRecentSearchProvider
from opportunity_agent.connectors.static_web_search_provider_registry import (
    StaticWebSearchProviderRegistry,
)
from opportunity_agent.domain.shared.identifiers import EntityId


class TavilySearchProviderSettings(BaseModel):
    """Bind Tavily to a registered source ID and keep its credential secret."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    api_key: SecretStr | None = None
    allow_keyless: bool = True
    request_timeout_seconds: float = Field(default=12.0, gt=0, le=30)
    max_results: int = Field(default=10, ge=1, le=20)

    @model_validator(mode="after")
    def require_key_or_keyless_mode(self) -> TavilySearchProviderSettings:
        if self.api_key is not None and not self.api_key.get_secret_value().strip():
            raise ValueError("Tavily API key cannot be blank.")
        if self.api_key is None and not self.allow_keyless:
            raise ValueError("Tavily API key is required when keyless mode is disabled.")
        return self


class XRecentSearchProviderSettings(BaseModel):
    """Bind X Recent Search to a governed source and keep its bearer token secret."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: UUID
    bearer_token: SecretStr
    request_timeout_seconds: float = Field(default=12.0, gt=0, le=30)
    max_results: int = Field(default=10, ge=10, le=20)

    @model_validator(mode="after")
    def require_bearer_token(self) -> XRecentSearchProviderSettings:
        if not self.bearer_token.get_secret_value().strip():
            raise ValueError("X API bearer token cannot be blank.")
        return self


class WebSearchSettings(BaseSettings):
    """Load provider bindings from SOURCE_SEARCH_* environment variables.

    Each provider source ID must already exist in PostgreSQL and have an explicit
    APPROVED SEARCH_PROVIDER/DISCOVER scope before the application will query it.
    """

    model_config = SettingsConfigDict(env_prefix="SOURCE_SEARCH_", extra="ignore")

    tavily: TavilySearchProviderSettings | None = None
    x_recent: XRecentSearchProviderSettings | None = None

    def create_registry(self, *, source_id: UUID | None = None) -> StaticWebSearchProviderRegistry:
        providers: list[WebSearchProvider] = []
        tavily = self.tavily
        if tavily is not None and (source_id is None or tavily.source_id == source_id):
            api_key = tavily.api_key.get_secret_value() if tavily.api_key is not None else None
            providers.append(
                TavilySearchProvider(
                    source_id=EntityId(tavily.source_id),
                    api_key=api_key,
                    allow_keyless=tavily.allow_keyless,
                    request_timeout_seconds=tavily.request_timeout_seconds,
                    max_results=tavily.max_results,
                )
            )
        x_recent = self.x_recent
        if x_recent is not None and (source_id is None or x_recent.source_id == source_id):
            providers.append(
                XRecentSearchProvider(
                    source_id=EntityId(x_recent.source_id),
                    bearer_token=x_recent.bearer_token.get_secret_value(),
                    request_timeout_seconds=x_recent.request_timeout_seconds,
                    max_results=x_recent.max_results,
                )
            )
        return StaticWebSearchProviderRegistry(providers)


__all__ = ["TavilySearchProviderSettings", "XRecentSearchProviderSettings", "WebSearchSettings"]
