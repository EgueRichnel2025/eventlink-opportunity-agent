"""Tests for registry installation and FastAPI transport lifecycle management."""

import asyncio
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException
from starlette.requests import Request

from opportunity_agent.api.dependencies import get_source_connector_registry
from opportunity_agent.bootstrap import install_source_connector_registry
from opportunity_agent.configuration import RssFeedSourceSettings, SourceConnectorSettings
from opportunity_agent.connectors.static_source_connector_registry import (
    StaticSourceConnectorRegistry,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.rss_feed_connector import RssFeedConnector


def make_request(app: FastAPI) -> Request:
    """Build a minimal Starlette request for a dependency-level unit test."""
    return Request({"type": "http", "app": app, "headers": [], "query_string": b""})


def test_bootstrap_installs_empty_registry_and_dependency_resolves_it() -> None:
    app = FastAPI()

    registry = install_source_connector_registry(app, SourceConnectorSettings())

    assert isinstance(registry, StaticSourceConnectorRegistry)
    assert registry.source_ids == ()
    assert app.state.source_connector_registry is registry
    assert get_source_connector_registry(make_request(app)) is registry
    assert len(app.router.on_shutdown) == 1
    asyncio.run(app.router.on_shutdown[0]())


def test_bootstrap_closes_configured_feed_http_client_at_shutdown() -> None:
    app = FastAPI()
    source_id = uuid4()
    settings = SourceConnectorSettings(
        rss_feeds=(
            RssFeedSourceSettings(
                source_id=source_id,
                feed_url="https://feed.example.test/opportunities.xml",
            ),
        )
    )

    registry = install_source_connector_registry(app, settings)
    connector = registry.get(EntityId(source_id))
    assert isinstance(connector, RssFeedConnector)
    assert connector._http_client.is_closed is False

    asyncio.run(app.router.on_shutdown[0]())

    assert connector._http_client.is_closed


def test_bootstrap_refuses_to_replace_an_already_installed_registry() -> None:
    app = FastAPI()
    original = install_source_connector_registry(app, SourceConnectorSettings())

    with pytest.raises(RuntimeError, match="already installed"):
        install_source_connector_registry(app, SourceConnectorSettings())

    assert app.state.source_connector_registry is original
    assert len(app.router.on_shutdown) == 1
    asyncio.run(app.router.on_shutdown[0]())


def test_registry_dependency_fails_closed_when_bootstrap_was_not_run() -> None:
    app = FastAPI()

    with pytest.raises(HTTPException) as error:
        get_source_connector_registry(make_request(app))

    assert error.value.status_code == 503
    assert error.value.detail == "Source connector registry is not configured."
