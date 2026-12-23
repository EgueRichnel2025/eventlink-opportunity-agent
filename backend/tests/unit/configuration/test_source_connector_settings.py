"""Tests for operator-controlled connector endpoint configuration."""

import asyncio
import json
from uuid import uuid4

import pytest
from pydantic import ValidationError

from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.configuration import SourceConnectorSettings
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id


def test_missing_connector_configuration_produces_empty_fail_closed_registry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.delenv("SOURCE_CONNECTOR_GRANTS_GOV", raising=False)

    registry = SourceConnectorSettings().create_registry()

    assert registry.source_ids == ()
    with pytest.raises(ApplicationResourceNotFound):
        registry.get(new_entity_id())


def test_grants_gov_configuration_binds_api_adapter_to_exact_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_GRANTS_GOV",
        json.dumps(
            {
                "source_id": str(source_id),
                "max_results_per_discovery": 6,
                "request_timeout_seconds": 7.0,
            }
        ),
    )

    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))

    assert registry.source_ids == (EntityId(source_id),)
    assert connector.source_id == EntityId(source_id)
    assert connector.connector_id == "grants-gov-api-v1"
    assert connector.content_type == "application/json"
    assert connector.discovery_required_operations
    assert "api.grants.gov" not in repr(settings)
    asyncio.run(registry.aclose())


def test_operator_json_configuration_binds_feed_url_to_exact_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_RSS_FEEDS",
        json.dumps(
            [
                {
                    "source_id": str(source_id),
                    "feed_url": "https://feed.example.test/opportunities.xml",
                    "content_type": "application/rss+xml",
                    "request_timeout_seconds": 5.0,
                    "max_feed_bytes": 4096,
                }
            ]
        ),
    )

    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))

    assert registry.source_ids == (EntityId(source_id),)
    assert connector.source_id == EntityId(source_id)
    assert connector.connector_id == "rss-atom-feed-v1"
    assert connector.content_type == "application/rss+xml"
    assert "https://feed.example.test/opportunities.xml" not in repr(settings)
    asyncio.run(registry.aclose())


def test_duplicate_source_configuration_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    source_id = str(uuid4())
    feed_config = {
        "source_id": source_id,
        "feed_url": "https://feed.example.test/opportunities.xml",
    }
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_RSS_FEEDS",
        json.dumps([feed_config, feed_config]),
    )

    with pytest.raises(ValueError, match="only one configured connector"):
        SourceConnectorSettings().create_registry()


def test_operator_configuration_rejects_insecure_http_before_registry_creation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_RSS_FEEDS",
        json.dumps(
            [
                {
                    "source_id": str(uuid4()),
                    "feed_url": "http://feed.example.test/opportunities.xml",
                }
            ]
        ),
    )

    with pytest.raises(ValidationError):
        SourceConnectorSettings()


def test_registry_can_materialize_one_selected_source_without_other_clients(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first_id = uuid4()
    second_id = uuid4()
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_RSS_FEEDS",
        json.dumps(
            [
                {
                    "source_id": str(first_id),
                    "feed_url": "https://first.example.test/feed.xml",
                },
                {
                    "source_id": str(second_id),
                    "feed_url": "https://second.example.test/feed.xml",
                },
            ]
        ),
    )
    settings = SourceConnectorSettings()

    registry = settings.create_registry(source_id=first_id)
    assert registry.source_ids == (EntityId(first_id),)
    asyncio.run(registry.aclose())

    missing_registry = settings.create_registry(source_id=uuid4())
    assert missing_registry.source_ids == ()
    asyncio.run(missing_registry.aclose())
