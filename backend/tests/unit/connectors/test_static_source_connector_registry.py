"""Tests for the immutable source-to-connector configuration registry."""

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.connectors.static_source_connector_registry import (
    StaticSourceConnectorRegistry,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
)


class MinimalConnector:
    """Small connector double exposing only registry metadata."""

    connector_id = "rss-atom-feed-v1"
    access_method = SourceAccessMethod.PUBLIC_FEED
    content_type = "application/rss+xml"
    supports_keyword_discovery = False

    def __init__(self, source_id) -> None:
        self.source_id = source_id

    def discovery_cursor_key(self, request):
        return None

    async def check_health(self):
        return SimpleNamespace(checked_at=datetime.now(UTC))

    async def discover(self, request):
        return SimpleNamespace(items=())

    async def aclose(self) -> None:
        """The test connector owns no external resources."""


def test_registry_resolves_exact_source_id_and_exposes_immutable_allowlist() -> None:
    first = MinimalConnector(new_entity_id())
    second = MinimalConnector(new_entity_id())
    registry = StaticSourceConnectorRegistry((first, second))

    assert registry.get(first.source_id) is first
    assert registry.get(second.source_id) is second
    assert registry.source_ids == (first.source_id, second.source_id)


def test_registry_rejects_unknown_source_without_fallback() -> None:
    registry = StaticSourceConnectorRegistry((MinimalConnector(new_entity_id()),))
    unknown_source_id = new_entity_id()

    with pytest.raises(ApplicationResourceNotFound) as error:
        registry.get(unknown_source_id)

    assert error.value.code == "APPLICATION_RESOURCE_NOT_FOUND"
    assert error.value.resource == "source connector configuration"
    assert error.value.identifier == str(unknown_source_id)


def test_registry_rejects_two_adapters_for_the_same_source() -> None:
    source_id = new_entity_id()

    with pytest.raises(ValueError, match="only one configured connector"):
        StaticSourceConnectorRegistry((MinimalConnector(source_id), MinimalConnector(source_id)))


def test_registry_allows_same_adapter_type_for_distinct_sources() -> None:
    first = MinimalConnector(new_entity_id())
    second = MinimalConnector(new_entity_id())

    registry = StaticSourceConnectorRegistry((first, second))

    assert registry.get(first.source_id).connector_id == registry.get(second.source_id).connector_id
