"""Offline tests for the bounded RSS/Atom feed adapter."""

from datetime import UTC, datetime

import httpx
import pytest

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
)
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)
from opportunity_agent.integrations.rss_feed_connector import RssFeedConnector

RSS = b"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel><title>Official opportunities</title>
<item><guid>grant-001</guid><title>Research grant</title>
<link>https://feed.example/opportunities/001</link>
<description><![CDATA[
<p>Funding for applied research.</p><script>ignore this</script>
]]></description>
<author>Research Office</author><pubDate>Tue, 15 Dec 2026 12:00:00 GMT</pubDate>
</item></channel></rss>"""

ATOM = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="en">
<title>Official opportunities</title><entry><id>tag:feed.example,2026:grant-002</id>
<title>Travel scholarship</title><link rel="alternate" href="https://feed.example/scholarships/002"/>
<summary>Support for graduate travel.</summary><author><name>Scholarship Office</name></author>
<updated>2026-12-15T12:00:00Z</updated></entry></feed>"""


def connector_for(
    handler,
    *,
    content_type: str = "application/rss+xml",
    max_feed_bytes: int = 2 * 1024 * 1024,
) -> tuple[RssFeedConnector, httpx.AsyncClient]:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        follow_redirects=False,
        trust_env=False,
    )
    connector = RssFeedConnector(
        source_id=new_entity_id(),
        feed_url="https://feed.example/opportunities.xml",
        content_type=content_type,
        max_feed_bytes=max_feed_bytes,
        http_client=client,
    )
    return connector, client


@pytest.mark.asyncio
async def test_rss_discovery_normalizes_content_and_provenance() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            headers={"content-type": "application/rss+xml; charset=utf-8"},
            content=RSS,
        )

    connector, client = connector_for(handler)
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=10))
    finally:
        await client.aclose()

    assert len(requests) == 1
    assert requests[0].method == "GET"
    assert requests[0].headers["accept"] == "application/rss+xml"
    assert result.source_id == connector.source_id
    assert result.content_type == "application/rss+xml"
    assert len(result.items) == 1
    item = result.items[0]
    assert item.identity.external_item_id == "grant-001"
    assert item.identity.canonical_url == "https://feed.example/opportunities/001"
    assert item.title == "Research grant"
    assert item.normalized_text == "Funding for applied research."
    assert item.author_label == "Research Office"
    assert item.provenance.connector_id == connector.connector_id
    assert item.provenance.source_id == connector.source_id
    assert item.published_at == datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    assert item.content_fingerprint is not None


@pytest.mark.asyncio
async def test_atom_discovery_extracts_entry_and_language() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/atom+xml"},
            content=ATOM,
        )

    connector, client = connector_for(handler, content_type="application/atom+xml")
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=1))
    finally:
        await client.aclose()

    assert len(result.items) == 1
    item = result.items[0]
    assert item.identity.external_item_id == "tag:feed.example,2026:grant-002"
    assert item.title == "Travel scholarship"
    assert item.normalized_text == "Support for graduate travel."
    assert str(item.language) == "en"


@pytest.mark.asyncio
async def test_health_check_validates_feed_root_without_returning_publications() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/rss+xml"},
            content=RSS,
        )

    connector, client = connector_for(handler)
    try:
        health = await connector.check_health()
    finally:
        await client.aclose()

    assert health.content_type == "application/rss+xml"
    assert health.bytes_received == len(RSS)
    assert health.checked_at.tzinfo is not None


@pytest.mark.asyncio
async def test_response_content_type_must_match_configured_feed_type() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"<html>not a feed</html>",
        )

    connector, client = connector_for(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
    finally:
        await client.aclose()

    assert captured.value.code == "FEED_CONTENT_TYPE_MISMATCH"
    assert captured.value.operational_status is OperationalStatus.DEGRADED


@pytest.mark.asyncio
async def test_dtd_and_entity_declarations_are_rejected() -> None:
    xml = b"""<?xml version="1.0"?>
<!DOCTYPE rss [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>
<rss version="2.0"><channel><title>&xxe;</title></channel></rss>"""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/rss+xml"},
            content=xml,
        )

    connector, client = connector_for(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
    finally:
        await client.aclose()

    assert captured.value.code == "FEED_XML_DTD_FORBIDDEN"


@pytest.mark.asyncio
async def test_response_size_is_bounded_by_content_length() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={
                "content-type": "application/rss+xml",
                "content-length": "2048",
            },
            content=b"x",
        )

    connector, client = connector_for(handler, max_feed_bytes=1024)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.discover(ConnectorDiscoveryRequest(None, None))
    finally:
        await client.aclose()

    assert captured.value.code == "FEED_RESPONSE_TOO_LARGE"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "expected"),
    [
        (401, OperationalStatus.AUTH_REQUIRED),
        (403, OperationalStatus.AUTH_REQUIRED),
        (429, OperationalStatus.RATE_LIMITED),
        (503, OperationalStatus.UNAVAILABLE),
    ],
)
async def test_http_failures_map_to_operational_status(
    status_code: int, expected: OperationalStatus
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code)

    connector, client = connector_for(handler)
    try:
        with pytest.raises(SourceConnectorFailure) as captured:
            await connector.check_health()
    finally:
        await client.aclose()

    assert captured.value.operational_status is expected


@pytest.mark.asyncio
async def test_redirect_is_not_followed() -> None:
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://other.example/feed"})

    connector, client = connector_for(handler)
    try:
        with pytest.raises(SourceConnectorFailure):
            await connector.check_health()
    finally:
        await client.aclose()

    assert requested == ["https://feed.example/opportunities.xml"]


def test_feed_url_requires_https_and_rejects_private_ip_literals() -> None:
    source_id = new_entity_id()
    with pytest.raises(ValueError):
        RssFeedConnector(source_id=source_id, feed_url="http://feed.example/rss")
    with pytest.raises(ValueError):
        RssFeedConnector(source_id=source_id, feed_url="https://127.0.0.1/rss")
    with pytest.raises(ValueError):
        RssFeedConnector(
            source_id=source_id,
            feed_url="https://user:password@feed.example/rss",
        )


@pytest.mark.asyncio
async def test_insecure_http_requires_explicit_development_opt_in() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                headers={"content-type": "application/rss+xml"},
                content=RSS,
            )
        ),
        follow_redirects=False,
    )
    connector = RssFeedConnector(
        source_id=new_entity_id(),
        feed_url="http://feed.example/rss",
        allow_insecure_http=True,
        http_client=client,
    )
    try:
        assert connector.content_type == "application/rss+xml"
        health = await connector.check_health()
        assert health.bytes_received == len(RSS)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_rss_item_preserves_only_explicitly_labelled_application_anchor_urls() -> None:
    document = b"""<?xml version=\"1.0\" encoding=\"utf-8\"?>
<rss version=\"2.0\"><channel><title>Open opportunities</title>
<item><guid>grant-application-link</guid><title>Research Fellowship</title>
<link>https://feed.example/fellowships/001</link>
<description><![CDATA[<p>Learn more <a href=\"https://feed.example/details\">here</a>.</p>
<p><a href=\"https://apply.example.org/form\">Official application form</a></p>]]></description>
</item></channel></rss>"""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/rss+xml"},
            content=document,
        )

    connector, client = connector_for(handler)
    try:
        result = await connector.discover(ConnectorDiscoveryRequest(None, None, limit=1))
    finally:
        await client.aclose()

    assert len(result.items) == 1
    assert result.items[0].normalized_text is not None
    assert "Application: https://apply.example.org/form" in result.items[0].normalized_text
    assert "Application: https://feed.example/details" not in result.items[0].normalized_text


def test_rss_connector_declares_that_it_cannot_filter_by_keyword() -> None:
    assert RssFeedConnector.supports_keyword_discovery is False
