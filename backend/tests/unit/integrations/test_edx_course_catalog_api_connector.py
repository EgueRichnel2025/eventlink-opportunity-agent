"""Contract tests for the authorized edX Course Catalog API connector."""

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
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)
from opportunity_agent.integrations.edx_course_catalog_api_connector import (
    EdXCourseCatalogApiConnector,
)

_COURSE = {
    "key": "course-v1:HarvardX+CS50+2026",
    "title": "Introduction to Computer Science",
    "short_description": "Must not be retained.",
    "full_description": "Must not be retained.",
    "marketing_url": "https://www.edx.org/learn/computer-science/harvard-university-cs50",
    "level_type": "introductory",
    "subjects": [{"name": "Computer Science"}, {"name": "Programming"}],
    "owners": [{"key": "HarvardX", "name": "Harvard University"}],
    "sponsors": [{"key": "Example", "name": "Example Foundation"}],
    "modified": "2026-12-20T10:00:00Z",
    "course_runs": [
        {
            "key": "course-v1:HarvardX+CS50+2026",
            "start": "2027-01-10T00:00:00Z",
            "end": "2027-06-10T00:00:00Z",
            "enrollment_start": "2026-12-01T00:00:00Z",
            "enrollment_end": "2027-03-01T00:00:00Z",
            "content_language": "en",
            "transcript_languages": ["en", "fr"],
            "pacing_type": "self-paced",
            "min_effort": 4,
            "max_effort": 8,
            "seats": [
                {"type": "audit", "price": "0.00", "currency": "USD"},
                {
                    "type": "verified",
                    "price": "149.00",
                    "currency": "USD",
                    "upgrade_deadline": "2027-03-01T00:00:00Z",
                },
            ],
        }
    ],
    "image": [{"src": "https://example.test/image.png"}],
    "video": [{"src": "https://example.test/video.mp4"}],
}


def _connector(
    handler,
) -> tuple[EdXCourseCatalogApiConnector, httpx.AsyncClient]:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
    )
    connector = EdXCourseCatalogApiConnector(
        source_id=EntityId(uuid4()),
        client_id="test-client",
        client_secret="test-secret",
        catalog_id=42,
        http_client=client,
    )
    return connector, client


def _auth_or_course_handler(
    *,
    course_results: list[object] | None = None,
    count: int = 1,
    next_page: str | None = None,
):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url == httpx.URL("https://api.edx.org/oauth2/v1/access_token"):
            assert request.method == "POST"
            assert "grant_type=client_credentials" in request.content.decode()
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json={"access_token": "test-jwt", "expires_in": 3600},
                request=request,
            )
        assert request.headers.get("Authorization") == "JWT test-jwt"
        if request.url.path == "/catalog/v1/catalogs/42/":
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json={"id": 42, "name": "EventLink courses"},
                request=request,
            )
        if request.url.path == "/catalog/v1/catalogs/42/courses/":
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json={
                    "count": count,
                    "next": next_page,
                    "previous": None,
                    "results": course_results if course_results is not None else [_COURSE],
                },
                request=request,
            )
        return httpx.Response(404, request=request)

    return handler


def test_health_checks_the_exact_edx_created_catalog() -> None:
    connector, client = _connector(_auth_or_course_handler())
    try:
        result = asyncio.run(connector.check_health())
        assert result.content_type == "application/json"
        assert result.bytes_received > 0
        assert result.checked_at.tzinfo == UTC
    finally:
        asyncio.run(client.aclose())


def test_discovery_keeps_only_compact_course_metadata_and_official_link() -> None:
    connector, client = _connector(_auth_or_course_handler())
    try:
        result = asyncio.run(
            connector.discover(ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10))
        )
        assert len(result.items) == 1
        item = result.items[0]
        metadata = json.loads(item.snippet or "{}")
        assert item.title == "Introduction to Computer Science"
        assert item.identity.external_item_id == "course-v1:HarvardX+CS50+2026"
        assert metadata["provider"] == "edX"
        assert metadata["organizations"] == ["Harvard University"]
        assert metadata["subjects"] == ["Computer Science", "Programming"]
        assert metadata["has_audit_track"] is True
        assert metadata["has_free_audit_track"] is True
        assert metadata["has_paid_or_verified_track"] is True
        assert metadata["course_runs"][0]["language"] == "en"
        assert metadata["course_runs"][0]["seats"][1]["price"] == "149.00"
        assert metadata["required_attribution"].startswith("Source : edX")
        assert "description" not in metadata
        assert "image" not in metadata
        assert "video" not in metadata
        assert item.normalized_text is None
        assert item.content_type == "application/json"
    finally:
        asyncio.run(client.aclose())


def test_keyword_discovery_filters_structured_course_fields_only() -> None:
    connector, client = _connector(_auth_or_course_handler())
    try:
        result = asyncio.run(
            connector.discover(
                ConnectorDiscoveryRequest(
                    query_id=None,
                    job_id=None,
                    limit=10,
                    keyword="programming",
                )
            )
        )
        assert [item.title for item in result.items] == ["Introduction to Computer Science"]
    finally:
        asyncio.run(client.aclose())


def test_pagination_advances_using_catalog_offset_and_page_fingerprint() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth2/v1/access_token":
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json={"access_token": "test-jwt", "expires_in": 3600},
                request=request,
            )
        if request.url.path.endswith("/courses/"):
            offset = int(request.url.params.get("offset", "0"))
            calls.append(offset)
            row = dict(_COURSE)
            row["key"] = f"course-{offset}"
            row["title"] = f"Course {offset}"
            row["marketing_url"] = f"https://www.edx.org/learn/course-{offset}"
            return httpx.Response(
                200,
                headers={"content-type": "application/json"},
                json={
                    "count": 2,
                    "next": (
                        "https://api.edx.org/catalog/v1/catalogs/42/courses/?limit=1&offset=1"
                        if offset == 0
                        else None
                    ),
                    "previous": None,
                    "results": [row],
                },
                request=request,
            )
        return httpx.Response(404, request=request)

    connector, client = _connector(handler)
    try:
        first = asyncio.run(
            connector.discover(ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=1))
        )
        assert first.pagination is not None
        assert first.pagination.next_start_record_num == 1
        second = asyncio.run(
            connector.discover(
                ConnectorDiscoveryRequest(
                    query_id=None,
                    job_id=None,
                    limit=1,
                    start_record_num=1,
                    previous_page_fingerprint=first.pagination.page_fingerprint,
                )
            )
        )
        assert second.items[0].title == "Course 1"
        assert second.pagination is not None
        assert second.pagination.next_start_record_num == 0
        assert calls == [0, 1]
    finally:
        asyncio.run(client.aclose())


def test_non_edx_marketing_url_is_discarded() -> None:
    row = dict(_COURSE)
    row["marketing_url"] = "https://evil.example/course"
    connector, client = _connector(_auth_or_course_handler(course_results=[row]))
    try:
        result = asyncio.run(
            connector.discover(ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10))
        )
        assert result.items == ()
    finally:
        asyncio.run(client.aclose())


def test_invalid_credentials_fail_with_auth_required_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, request=request)

    connector, client = _connector(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as error:
            asyncio.run(connector.check_health())
        assert error.value.code == "EDX_API_CREDENTIALS_REJECTED"
        assert error.value.operational_status is OperationalStatus.AUTH_REQUIRED
    finally:
        asyncio.run(client.aclose())


def test_audit_seat_without_explicit_zero_price_is_not_advertised_as_free() -> None:
    row = json.loads(json.dumps(_COURSE))
    row["course_runs"][0]["seats"][0].pop("price")
    connector, client = _connector(_auth_or_course_handler(course_results=[row]))
    try:
        result = asyncio.run(
            connector.discover(ConnectorDiscoveryRequest(query_id=None, job_id=None, limit=10))
        )
        metadata = json.loads(result.items[0].snippet or "{}")
        assert metadata["has_audit_track"] is True
        assert metadata["has_free_audit_track"] is False
    finally:
        asyncio.run(client.aclose())


def test_keyword_filter_matches_tokens_across_title_and_subject_fields() -> None:
    connector, client = _connector(_auth_or_course_handler())
    try:
        result = asyncio.run(
            connector.discover(
                ConnectorDiscoveryRequest(
                    query_id=None,
                    job_id=None,
                    limit=10,
                    keyword="computer programming",
                )
            )
        )
        assert [item.title for item in result.items] == ["Introduction to Computer Science"]
    finally:
        asyncio.run(client.aclose())
