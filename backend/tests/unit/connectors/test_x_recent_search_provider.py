"""Contract and transport tests for X API v2 Recent Search."""

from uuid import UUID

import httpx
import pytest

from opportunity_agent.application.contracts.web_search import WebSearchRequest
from opportunity_agent.application.errors import WebSearchProviderFailure
from opportunity_agent.connectors.search.x_recent_search_provider import XRecentSearchProvider
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)

SOURCE_ID = EntityId(UUID("01a2b806-74e0-7abc-8def-123456789012"))


def _provider_response() -> dict[str, object]:
    return {
        "data": [
            {
                "id": "2012345678901234567",
                "text": "Applications are open for an AI research fellowship in Africa.",
                "created_at": "2026-12-27T10:30:00.000Z",
            },
            {
                "id": "2012345678901234568",
                "text": "Scholarship opportunity for engineering students.",
                "created_at": "2026-12-26T09:00:00.000Z",
            },
        ],
        "meta": {"result_count": 2},
    }


@pytest.mark.asyncio
async def test_recent_search_sends_bearer_and_bounded_single_page_request() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["request"] = request
        return httpx.Response(200, json=_provider_response())

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    provider = XRecentSearchProvider(
        source_id=SOURCE_ID,
        bearer_token="x-unit-test-secret",
        http_client=client,
        max_results=10,
    )
    result = await provider.search(
        WebSearchRequest(query='("scholarship" OR fellowship) Africa', max_results=10)
    )

    request = captured["request"]
    assert isinstance(request, httpx.Request)
    assert request.method == "GET"
    assert request.url.host == "api.x.com"
    assert request.url.path == "/2/tweets/search/recent"
    assert request.headers["Authorization"] == "Bearer x-unit-test-secret"
    assert request.url.params["max_results"] == "10"
    assert request.url.params["tweet.fields"] == "created_at"
    assert "expansions" not in request.url.params
    assert "user.fields" not in request.url.params
    assert request.url.params["query"] == '("scholarship" OR fellowship) Africa'
    assert result.source_id == SOURCE_ID
    assert result.provider_id == "x-recent-search-v2"
    assert result.credits_used == 2
    assert len(result.results) == 2
    assert result.results[0].title == "Publication sur X"
    assert result.results[0].url == "https://x.com/i/web/status/2012345678901234567"
    assert result.results[0].published_date == "2026-12-27T10:30:00.000Z"
    assert "research fellowship" in result.results[0].content
    await client.aclose()


@pytest.mark.asyncio
async def test_recent_search_requests_minimum_ten_but_returns_only_requested_count() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["request"] = request
        return httpx.Response(200, json=_provider_response())

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=False)
    provider = XRecentSearchProvider(source_id=SOURCE_ID, bearer_token="token", http_client=client)
    result = await provider.search(WebSearchRequest(query="scholarships", max_results=1))

    request = captured["request"]
    assert isinstance(request, httpx.Request)
    assert request.url.params["max_results"] == "10"
    assert len(result.results) == 1
    assert result.credits_used == 2
    await client.aclose()


@pytest.mark.asyncio
async def test_missing_data_with_zero_results_returns_empty_response() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"meta": {"result_count": 0}})
        ),
        follow_redirects=False,
    )
    provider = XRecentSearchProvider(source_id=SOURCE_ID, bearer_token="token", http_client=client)
    result = await provider.search(WebSearchRequest(query="no matches"))
    assert result.results == ()
    assert result.credits_used == 0
    await client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "expected_code", "expected_status"),
    [
        (401, "X_API_AUTH_REQUIRED", OperationalStatus.AUTH_REQUIRED),
        (403, "X_API_AUTH_REQUIRED", OperationalStatus.AUTH_REQUIRED),
        (402, "X_API_CREDITS_EXHAUSTED", OperationalStatus.RATE_LIMITED),
        (429, "X_API_RATE_LIMITED", OperationalStatus.RATE_LIMITED),
        (503, "X_API_UPSTREAM_UNAVAILABLE", OperationalStatus.UNAVAILABLE),
        (400, "X_API_REQUEST_REJECTED", OperationalStatus.DEGRADED),
    ],
)
async def test_http_errors_are_mapped_without_leaking_provider_body(
    status_code: int,
    expected_code: str,
    expected_status: OperationalStatus,
) -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(status_code, text="private account diagnostics")
        ),
        follow_redirects=False,
    )
    provider = XRecentSearchProvider(source_id=SOURCE_ID, bearer_token="token", http_client=client)
    with pytest.raises(WebSearchProviderFailure) as raised:
        await provider.search(WebSearchRequest(query="AI internship"))
    assert raised.value.code == expected_code
    assert raised.value.operational_status is expected_status
    assert "private account diagnostics" not in str(raised.value)
    await client.aclose()


@pytest.mark.asyncio
async def test_rejects_non_json_and_oversized_responses() -> None:
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text="not json")),
        follow_redirects=False,
    )
    provider = XRecentSearchProvider(source_id=SOURCE_ID, bearer_token="token", http_client=client)
    with pytest.raises(WebSearchProviderFailure) as raised:
        await provider.search(WebSearchRequest(query="AI internship"))
    assert raised.value.code == "X_API_CONTENT_TYPE_INVALID"
    await client.aclose()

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
    provider = XRecentSearchProvider(source_id=SOURCE_ID, bearer_token="token", http_client=client)
    with pytest.raises(WebSearchProviderFailure) as raised:
        await provider.search(WebSearchRequest(query="AI internship"))
    assert raised.value.code == "X_API_RESPONSE_TOO_LARGE"
    await client.aclose()


@pytest.mark.asyncio
async def test_rejects_malformed_post_ids_and_deduplicates_posts() -> None:
    payload = {
        "data": [
            {"id": "bad/id", "text": "Invalid post identifier"},
            {"id": "2012345678901234567", "text": "Valid post"},
            {"id": "2012345678901234567", "text": "Duplicate post"},
        ],
        "meta": {"result_count": 3},
    }
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
        follow_redirects=False,
    )
    provider = XRecentSearchProvider(source_id=SOURCE_ID, bearer_token="token", http_client=client)
    result = await provider.search(WebSearchRequest(query="opportunity"))
    assert len(result.results) == 1
    assert result.results[0].url.endswith("/2012345678901234567")
    await client.aclose()


def test_provider_requires_bearer_token_and_valid_result_limit() -> None:
    with pytest.raises(ValueError, match="bearer token"):
        XRecentSearchProvider(source_id=SOURCE_ID, bearer_token=" ")
    with pytest.raises(ValueError, match="between 10 and 20"):
        XRecentSearchProvider(source_id=SOURCE_ID, bearer_token="token", max_results=5)


@pytest.mark.asyncio
async def test_provider_rejects_request_over_configured_cap_before_network_call() -> None:
    provider = XRecentSearchProvider(source_id=SOURCE_ID, bearer_token="token", max_results=10)
    with pytest.raises(ValueError, match="configured limit"):
        await provider.search(WebSearchRequest(query="opportunities", max_results=11))
    await provider.aclose()
