"""Immutable registry of explicitly configured external Web search providers."""

from collections.abc import Iterable

from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.application.ports.web_search_provider import WebSearchProvider
from opportunity_agent.application.ports.web_search_provider_registry import (
    WebSearchProviderRegistry,
)
from opportunity_agent.domain.shared.identifiers import EntityId


class StaticWebSearchProviderRegistry(WebSearchProviderRegistry):
    """Bind each governed source ID to one preconfigured provider adapter."""

    def __init__(self, providers: Iterable[WebSearchProvider]) -> None:
        registry: dict[EntityId, WebSearchProvider] = {}
        for provider in providers:
            if provider.source_id in registry:
                raise ValueError("A search source may have only one configured provider.")
            registry[provider.source_id] = provider
        self._providers = registry

    @property
    def source_ids(self) -> tuple[EntityId, ...]:
        return tuple(sorted(self._providers, key=str))

    def get(self, source_id: EntityId) -> WebSearchProvider:
        provider = self._providers.get(source_id)
        if provider is None:
            raise ApplicationResourceNotFound("WebSearchProvider", str(source_id))
        return provider


__all__ = ["StaticWebSearchProviderRegistry"]
