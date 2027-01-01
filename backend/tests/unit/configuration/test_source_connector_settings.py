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
    monkeypatch.delenv("SOURCE_CONNECTOR_OPPORTUNITIES_FOR_AFRICANS", raising=False)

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


def test_eu_funding_tenders_configuration_binds_only_the_registered_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.delenv("SOURCE_CONNECTOR_GRANTS_GOV", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_EU_FUNDING_TENDERS",
        json.dumps(
            {
                "source_id": str(source_id),
                "max_results_per_discovery": 30,
                "request_timeout_seconds": 18.0,
            }
        ),
    )

    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))

    assert registry.source_ids == (EntityId(source_id),)
    assert connector.source_id == EntityId(source_id)
    assert connector.connector_id == "eu-funding-tenders-api-v1"
    assert connector.content_type == "application/json"
    assert connector.supports_keyword_discovery is True
    assert "api.tech.ec.europa.eu" not in repr(settings)
    asyncio.run(registry.aclose())


def test_duplicate_eu_source_id_is_rejected_across_connector_types(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = str(uuid4())
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_GRANTS_GOV",
        json.dumps({"source_id": source_id}),
    )
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_EU_FUNDING_TENDERS",
        json.dumps({"source_id": source_id}),
    )

    with pytest.raises(ValueError, match="only one configured connector"):
        SourceConnectorSettings()


def test_catalog_source_ids_include_only_configured_official_json_api_sources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    grants_id = uuid4()
    eu_id = uuid4()
    rss_id = uuid4()
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_GRANTS_GOV",
        json.dumps({"source_id": str(grants_id)}),
    )
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_EU_FUNDING_TENDERS",
        json.dumps({"source_id": str(eu_id)}),
    )
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_RSS_FEEDS",
        json.dumps([{"source_id": str(rss_id), "feed_url": "https://feed.example.test/feed.xml"}]),
    )

    settings = SourceConnectorSettings()

    assert settings.catalog_source_ids == (grants_id, eu_id)


def test_anpe_sica_configuration_binds_only_the_registered_public_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.delenv("SOURCE_CONNECTOR_GRANTS_GOV", raising=False)
    monkeypatch.delenv("SOURCE_CONNECTOR_EU_FUNDING_TENDERS", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_ANPE_SICA",
        json.dumps(
            {
                "source_id": str(source_id),
                "max_results_per_discovery": 4,
                "request_timeout_seconds": 9.0,
            }
        ),
    )

    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))

    assert registry.source_ids == (EntityId(source_id),)
    assert connector.source_id == EntityId(source_id)
    assert connector.connector_id == "anpe-sica-partner-offers-api-v1"
    assert connector.content_type == "application/json"
    assert connector.supports_keyword_discovery is False
    assert settings.catalog_source_ids == (source_id,)
    asyncio.run(registry.aclose())


def test_anpe_sica_source_id_cannot_be_reused_by_another_connector_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = str(uuid4())
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_ANPE_SICA",
        json.dumps({"source_id": source_id}),
    )
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_GRANTS_GOV",
        json.dumps({"source_id": source_id}),
    )

    with pytest.raises(ValueError, match="only one configured connector"):
        SourceConnectorSettings()


def test_jobicy_configuration_binds_only_the_registered_public_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    for variable in (
        "SOURCE_CONNECTOR_RSS_FEEDS",
        "SOURCE_CONNECTOR_GRANTS_GOV",
        "SOURCE_CONNECTOR_EU_FUNDING_TENDERS",
        "SOURCE_CONNECTOR_ANPE_SICA",
    ):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_JOBICY",
        json.dumps(
            {
                "source_id": str(source_id),
                "max_results_per_discovery": 40,
                "request_timeout_seconds": 18.0,
            }
        ),
    )

    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))

    assert registry.source_ids == (EntityId(source_id),)
    assert connector.source_id == EntityId(source_id)
    assert connector.connector_id == "jobicy-public-jobs-api-v1"
    assert connector.content_type == "application/json"
    assert connector.supports_keyword_discovery is True
    assert settings.catalog_source_ids == (source_id,)
    asyncio.run(registry.aclose())


def test_jobicy_source_id_cannot_be_reused_by_another_connector_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = str(uuid4())
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_JOBICY",
        json.dumps({"source_id": source_id}),
    )
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_GRANTS_GOV",
        json.dumps({"source_id": source_id}),
    )

    with pytest.raises(ValueError, match="only one configured connector"):
        SourceConnectorSettings()


def test_remote_ok_configuration_binds_only_the_registered_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_REMOTE_OK",
        json.dumps(
            {
                "source_id": str(source_id),
                "max_results_per_discovery": 80,
                "request_timeout_seconds": 9.0,
            }
        ),
    )

    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))

    assert registry.source_ids == (EntityId(source_id),)
    assert connector.connector_id == "remote-ok-public-jobs-api-v1"
    assert connector.content_type == "application/json"
    assert connector.supports_keyword_discovery is True
    assert settings.catalog_source_ids == (source_id,)
    asyncio.run(registry.aclose())


def test_opportunities_for_africans_configuration_binds_the_reviewed_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_OPPORTUNITIES_FOR_AFRICANS",
        json.dumps(
            {
                "source_id": str(source_id),
                "max_results_per_discovery": 30,
                "request_timeout_seconds": 9.0,
            }
        ),
    )

    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))

    assert connector.source_id == EntityId(source_id)
    assert connector.connector_id == "opportunities-for-africans-rss-v1"
    assert connector.content_type == "application/rss+xml"
    assert connector.access_method.value == "PUBLIC_FEED"
    assert settings.catalog_source_ids == (source_id,)
    assert "opportunitiesforafricans.com" not in repr(settings)
    asyncio.run(registry.aclose())


def test_opportunities_for_africans_source_id_cannot_be_reused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = str(uuid4())
    monkeypatch.setenv("SOURCE_CONNECTOR_GRANTS_GOV", json.dumps({"source_id": source_id}))
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_OPPORTUNITIES_FOR_AFRICANS",
        json.dumps({"source_id": source_id}),
    )

    with pytest.raises(ValueError, match="only one configured connector"):
        SourceConnectorSettings()


def test_himalayas_configuration_binds_only_the_reviewed_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_HIMALAYAS_REMOTE_JOBS",
        json.dumps(
            {
                "source_id": str(source_id),
                "max_results_per_discovery": 20,
                "request_timeout_seconds": 12.0,
                "country_code": "BJ",
            }
        ),
    )

    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))

    assert registry.source_ids == (EntityId(source_id),)
    assert connector.connector_id == "himalayas-remote-jobs-public-api-v1"
    assert connector.content_type == "application/json"
    assert connector.supports_keyword_discovery is True
    assert settings.catalog_source_ids == (source_id,)
    asyncio.run(registry.aclose())


def test_himalayas_source_id_cannot_be_reused_by_another_connector_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = str(uuid4())
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_HIMALAYAS_REMOTE_JOBS",
        json.dumps({"source_id": source_id}),
    )
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_GRANTS_GOV",
        json.dumps({"source_id": source_id}),
    )

    with pytest.raises(ValueError, match="only one configured connector"):
        SourceConnectorSettings()


def test_edx_course_catalog_configuration_binds_approved_credentials_to_exact_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_EDX_COURSE_CATALOG",
        json.dumps(
            {
                "source_id": str(source_id),
                "client_id": "edx-client-id",
                "client_secret": "do-not-print-this-secret",
                "catalog_id": 42,
                "max_results_per_discovery": 30,
                "request_timeout_seconds": 9.0,
            }
        ),
    )

    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))

    assert registry.source_ids == (EntityId(source_id),)
    assert source_id in settings.catalog_source_ids
    assert connector.source_id == EntityId(source_id)
    assert connector.connector_id == "edx-course-catalog-api-v1"
    assert connector.content_type == "application/json"
    assert "do-not-print-this-secret" not in repr(settings)
    asyncio.run(registry.aclose())


def test_edx_catalog_source_id_must_not_be_reused_by_another_connector(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = str(uuid4())
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_EDX_COURSE_CATALOG",
        json.dumps(
            {
                "source_id": source_id,
                "client_id": "edx-client-id",
                "client_secret": "edx-client-secret",
                "catalog_id": 42,
            }
        ),
    )
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_REMOTE_OK",
        json.dumps({"source_id": source_id}),
    )

    with pytest.raises(ValueError, match="only one configured connector"):
        SourceConnectorSettings()


def test_jubajobs_config_binds_each_fixed_feed_to_its_own_source() -> None:
    source_ids = [uuid4() for _ in range(3)]
    settings = SourceConnectorSettings.model_validate(
        {
            "jubajobs_feeds": [
                {"source_id": str(source_ids[0]), "feed_type": "jobs"},
                {"source_id": str(source_ids[1]), "feed_type": "tenders"},
                {"source_id": str(source_ids[2]), "feed_type": "opportunities"},
            ]
        }
    )
    registry = settings.create_registry()
    try:
        connectors = [registry.get(EntityId(source_id)) for source_id in source_ids]
        assert [connector.connector_id for connector in connectors] == [
            "jubajobs-jobs-rss-v1",
            "jubajobs-tenders-rss-v1",
            "jubajobs-opportunities-rss-v1",
        ]
        assert all(connector.content_type == "application/rss+xml" for connector in connectors)
        assert settings.catalog_source_ids == tuple(source_ids)
    finally:
        asyncio.run(registry.aclose())


def test_jubajobs_rejects_duplicate_feed_types_and_duplicate_source_ids() -> None:
    first_id = uuid4()
    second_id = uuid4()
    with pytest.raises(ValidationError):
        SourceConnectorSettings.model_validate(
            {
                "jubajobs_feeds": [
                    {"source_id": str(first_id), "feed_type": "jobs"},
                    {"source_id": str(second_id), "feed_type": "jobs"},
                ]
            }
        )
    with pytest.raises(ValidationError):
        SourceConnectorSettings.model_validate(
            {
                "jubajobs_feeds": [
                    {"source_id": str(first_id), "feed_type": "jobs"},
                    {"source_id": str(first_id), "feed_type": "tenders"},
                ]
            }
        )


def test_grants_watch_configuration_binds_registry_api_to_exact_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_GRANTS_WATCH",
        json.dumps({"source_id": str(source_id), "max_results_per_discovery": 40}),
    )
    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))
    assert registry.source_ids == (EntityId(source_id),)
    assert connector.connector_id == "grants-watch-funding-api-v2"
    assert connector.content_type == "application/json"
    assert settings.catalog_source_ids == (source_id,)
    asyncio.run(registry.aclose())


def test_the_stack_configuration_binds_public_jobs_api_to_exact_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_THE_STACK_JOBS",
        json.dumps({"source_id": str(source_id), "max_results_per_discovery": 75}),
    )
    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))
    assert registry.source_ids == (EntityId(source_id),)
    assert connector.connector_id == "the-stack-public-jobs-api-v1"
    assert connector.content_type == "application/json"
    assert settings.catalog_source_ids == (source_id,)
    asyncio.run(registry.aclose())


def test_world_bank_procurement_configuration_binds_dataset_to_exact_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_WORLD_BANK_PROCUREMENT",
        json.dumps({"source_id": str(source_id), "max_results_per_discovery": 80}),
    )
    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))
    assert registry.source_ids == (EntityId(source_id),)
    assert connector.connector_id == "world-bank-procurement-notice-api-v1"
    assert connector.content_type == "application/json"
    assert settings.catalog_source_ids == (source_id,)
    asyncio.run(registry.aclose())


def test_ted_configuration_binds_anonymous_search_api_to_exact_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.delenv("SOURCE_CONNECTOR_RSS_FEEDS", raising=False)
    monkeypatch.setenv(
        "SOURCE_CONNECTOR_TED_NOTICES",
        json.dumps(
            {"source_id": str(source_id), "max_results_per_discovery": 80, "lookback_days": 45}
        ),
    )
    settings = SourceConnectorSettings()
    registry = settings.create_registry()
    connector = registry.get(EntityId(source_id))
    assert registry.source_ids == (EntityId(source_id),)
    assert connector.connector_id == "ted-public-notices-search-api-v3"
    assert connector.content_type == "application/json"
    assert settings.catalog_source_ids == (source_id,)
    asyncio.run(registry.aclose())
