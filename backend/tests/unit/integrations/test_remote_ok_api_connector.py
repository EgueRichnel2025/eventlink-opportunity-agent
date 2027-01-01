"""Contract tests for the metadata-only Remote OK public API connector."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC
from uuid import uuid4

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.remote_ok_api_connector import RemoteOkApiConnector

_LEGAL = {
    "legal": (
        "API Terms of Service: Please link back (with follow, and without nofollow!) "
        "to the URL on Remote OK and mention Remote OK as a source. "
        "Please don't use the Remote OK logo without written permission."
    )
}


def _job(**overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "id": "12345",
        "position": "Python Engineer",
        "company": "Example Ltd",
        "location": "Worldwide",
        "tags": ["python", "backend"],
        "date": "2026-12-30T10:00:00+00:00",
        "url": "https://remoteok.com/remote-jobs/python-engineer-example-12345",
        "salary_min": 80000,
        "salary_max": 120000,
        "description": "<p>Must not be retained.</p>",
        "logo": "https://remoteok.com/logo.png",
    }
    value.update(overrides)
    return value


def _connector(payload: list[object]) -> tuple[RemoteOkApiConnector, httpx.AsyncClient]:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == httpx.URL("https://remoteok.com/api")
        return httpx.Response(
            200, headers={"content-type": "application/json"}, json=payload, request=request
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    return RemoteOkApiConnector(source_id=EntityId(uuid4()), http_client=client), client


def test_discovery_keeps_only_structured_metadata_and_original_link() -> None:
    connector, client = _connector([_LEGAL, _job()])
    try:
        result = asyncio.run(
            connector.discover(ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10))
        )
        assert len(result.items) == 1
        item = result.items[0]
        metadata = json.loads(item.snippet or "{}")
        assert item.title == "Python Engineer"
        assert (
            item.identity.canonical_url
            == "https://remoteok.com/remote-jobs/python-engineer-example-12345"
        )
        assert metadata["provider"] == "Remote OK"
        assert metadata["required_attribution"].startswith("Source : Remote OK")
        assert metadata["salary_min"] == 80000
        assert metadata["salary_currency"] is None
        assert metadata["salary_period"] is None
        assert "description" not in metadata
        assert "logo" not in metadata
        assert item.normalized_text is None
    finally:
        asyncio.run(client.aclose())


def test_discovery_keyword_filters_structured_fields() -> None:
    connector, client = _connector(
        [
            _LEGAL,
            _job(),
            _job(
                id="12346",
                position="Designer",
                url="https://remoteok.com/remote-jobs/designer-12346",
                tags=["design"],
            ),
        ]
    )
    try:
        result = asyncio.run(
            connector.discover(
                ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10, keyword="python")
            )
        )
        assert [item.title for item in result.items] == ["Python Engineer"]
    finally:
        asyncio.run(client.aclose())


def test_missing_api_attribution_notice_fails_closed() -> None:
    connector, client = _connector([{"legal": "No attribution terms"}, _job()])
    try:
        with pytest.raises(Exception) as error:
            asyncio.run(connector.check_health())
        assert getattr(error.value, "code", None) == "REMOTE_OK_TERMS_NOTICE_INVALID"
    finally:
        asyncio.run(client.aclose())


def test_external_job_url_is_rejected() -> None:
    connector, client = _connector([_LEGAL, _job(url="https://evil.example/jobs/12345")])
    try:
        result = asyncio.run(
            connector.discover(ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10))
        )
        assert result.items == ()
    finally:
        asyncio.run(client.aclose())


def test_health_check_validates_live_envelope_shape() -> None:
    connector, client = _connector([_LEGAL, _job()])
    try:
        result = asyncio.run(connector.check_health())
        assert result.content_type == "application/json"
        assert result.bytes_received > 0
        assert result.checked_at.tzinfo == UTC
    finally:
        asyncio.run(client.aclose())
