"""Contract and transport tests for the Tavily Search API adapter."""

import json
from uuid import UUID

import httpx
import pytest

from opportunity_agent.application.contracts.web_search import WebSearchRequest
from opportunity_agent.application.errors import WebSearchProviderFailure
from opportunity_agent.connectors.search.tavily_search_provider import TavilySearchProvider
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)

SOURCE_ID = EntityId(UUID("01a29233-74a7-7608-9f93-3483853fa4d5"))


def _provider_response() -> dict[str, object]:
    return {
        "query": "AI scholarships for African students",
        "response_time": 0.42,
        "credits_used": 1,
        "results": [
            {
                "title": "African Student Fellowship",
                "url": "https://example.org/fellowship#apply",
                "content": "Official fellowship details and application information.",
                "score": 0.91,
                "published_date": "2026-12-20",
            },
            {
                "title": "Duplicate URL with fragment removed",
                "url": "https://example.org/fellowship",
                "content": "Duplicate result.",
                "score": 0.82,
            },
            {
                "title": "Unsafe URL",
                "url": "http://127.0.0.1/admin",
                "content": "Must be discarded.",
                "score": 0.8,
            },
            {"title": "Missing URL", "content": "Must be discarded."},
        ],
    }


@pytest.mark.asyncio
async def test_keyless_search_uses_basic_depth_and_normalizes_only_safe_hits() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["headers"] = request.headers
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json=_provider_response())

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    provider = TavilySearchProvider(source_id=SOURCE_ID, http_client=client, max_results=10)
    result = await provider.search(
        WebSearchRequest(query="AI scholarships for African students", max_results=5)
    )

    headers = captured["headers"]
    body = captured["body"]
    assert isinstance(headers, httpx.Headers)
    assert headers["X-Tavily-Access-Mode"] == "keyless"
    assert "Authorization" not in headers
    assert isinstance(body, dict)
    assert body["search_depth"] == "basic"
    assert body["max_results"] == 5
    assert body["topic"] == "general"
    assert body["include_answer"] is False
    assert body["include_raw_content"] is False
    assert body["include_images"] is False
    assert result.source_id == SOURCE_ID
    assert result.provider_id == "tavily-search-v1"
    assert result.credits_used == 1
    assert len(result.results) == 1
    assert result.results[0].url == "https://example.org/fellowship"
    assert result.results[0].score == 0.91
    await client.aclose()


@pytest.mark.asyncio
async def test_api_key_is_sent_only_as_bearer_header() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["headers"] = request.headers
        return httpx.Response(200, json={"results": []})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    provider = TavilySearchProvider(
        source_id=SOURCE_ID,
        api_key="tvly-unit-test-secret",
        http_client=client,
    )
    await provider.search(WebSearchRequest(query="Benin student scholarships"))
    headers = captured["headers"]
    assert isinstance(headers, httpx.Headers)
    assert headers["Authorization"] == "Bearer tvly-unit-test-secret"
    assert "X-Tavily-Access-Mode" not in headers
    await client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "expected_code", "expected_status"),
    [
        (401, "TAVILY_AUTH_REQUIRED", OperationalStatus.AUTH_REQUIRED),
        (403, "TAVILY_AUTH_REQUIRED", OperationalStatus.AUTH_REQUIRED),
        (429, "TAVILY_RATE_LIMITED", OperationalStatus.RATE_LIMITED),
        (503, "TAVILY_UPSTREAM_UNAVAILABLE", OperationalStatus.UNAVAILABLE),
        (400, "TAVILY_REQUEST_REJECTED", OperationalStatus.DEGRADED),
    ],
)
async def test_provider_http_errors_are_mapped_without_leaking_response_body(
    status_code: int,
    expected_code: str,
    expected_status: OperationalStatus,
) -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(status_code, text="secret provider diagnostics")
        ),
        follow_redirects=False,
    )
    provider = TavilySearchProvider(source_id=SOURCE_ID, http_client=client)
    with pytest.raises(WebSearchProviderFailure) as raised:
        await provider.search(WebSearchRequest(query="Open scholarships"))
    assert raised.value.code == expected_code
    assert raised.value.operational_status is expected_status
    assert "secret provider diagnostics" not in str(raised.value)
    await client.aclose()


@pytest.mark.asyncio
async def test_rejects_non_json_response() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text="not json")),
        follow_redirects=False,
    )
    provider = TavilySearchProvider(source_id=SOURCE_ID, http_client=client)
    with pytest.raises(WebSearchProviderFailure) as raised:
        await provider.search(WebSearchRequest(query="Open scholarships"))
    assert raised.value.code == "TAVILY_CONTENT_TYPE_INVALID"
    await client.aclose()


@pytest.mark.asyncio
async def test_rejects_response_over_provider_size_limit() -> None:
    class LargeBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"{" + (b" " * (2 * 1024 * 1024)) + b"}"

        async def aclose(self) -> None:
            return None

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                headers={"content-type": "application/json"},
                stream=LargeBody(),
            )
        ),
        follow_redirects=False,
    )
    provider = TavilySearchProvider(source_id=SOURCE_ID, http_client=client)
    with pytest.raises(WebSearchProviderFailure) as raised:
        await provider.search(WebSearchRequest(query="Open scholarships"))
    assert raised.value.code == "TAVILY_RESPONSE_TOO_LARGE"
    await client.aclose()


def test_provider_requires_key_or_explicit_keyless_access() -> None:
    with pytest.raises(ValueError, match="API key"):
        TavilySearchProvider(source_id=SOURCE_ID, allow_keyless=False)


@pytest.mark.asyncio
async def test_provider_bounds_result_limit_and_search_query() -> None:
    with pytest.raises(ValueError, match="between 1 and 20"):
        WebSearchRequest(query="valid", max_results=21)
    with pytest.raises(ValueError, match="between 1 and 500"):
        WebSearchRequest(query="   ")
    with pytest.raises(ValueError, match="topic"):
        WebSearchRequest(query="valid", topic="private")
    provider = TavilySearchProvider(source_id=SOURCE_ID, max_results=2)
    # Search checks the operator limit before attempting any network request.
    with pytest.raises(ValueError, match="configured limit"):
        await provider.search(WebSearchRequest(query="valid", max_results=3))
    await provider.aclose()
