"""Governed Tavily Search adapter with bounded responses and no implicit storage."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import cast

import httpx

from opportunity_agent.application.contracts.web_search import (
    WebSearchHit,
    WebSearchRequest,
    WebSearchResponse,
)
from opportunity_agent.application.errors.web_search_provider_failure import (
    WebSearchProviderFailure,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceAccessMethod,
)
from opportunity_agent.integrations.common.http.public_network_transport import (
    PublicNetworkAsyncHTTPTransport,
    configured_egress_proxy_url,
)

_SEARCH_URL = "https://api.tavily.com/search"
_JSON_CONTENT_TYPE = "application/json"
_MAX_RESPONSE_BYTES = 2 * 1024 * 1024
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (Tavily Web search adapter)"


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, *, maximum: int) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    if not normalized:
        return None
    return normalized[:maximum]


class TavilySearchProvider:
    """Call Tavily's Search API without persisting provider responses.

    When no API key is configured, the adapter can optionally use Tavily's
    documented keyless mode. Keyless access is free but rate-limited. Basic search
    is used by default to consume one credit per keyed request; AI answers, raw page
    contents, images, crawl and extract results are deliberately not requested.
    """

    provider_id = "tavily-search-v1"
    access_method = SourceAccessMethod.SEARCH_PROVIDER
    content_type = _JSON_CONTENT_TYPE

    def __init__(
        self,
        *,
        source_id: EntityId,
        api_key: str | None = None,
        allow_keyless: bool = True,
        request_timeout_seconds: float = 12.0,
        max_results: int = 10,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if api_key is not None and not api_key.strip():
            raise ValueError("Tavily API key cannot be blank.")
        if api_key is None and not allow_keyless:
            raise ValueError("Tavily requires an API key when keyless access is disabled.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("Tavily timeout must be between 0 and 30 seconds.")
        if type(max_results) is not int or not 1 <= max_results <= 20:
            raise ValueError("Tavily result limit must be between 1 and 20.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected Tavily HTTP clients must disable redirects.")

        self._source_id = source_id
        self._api_key = api_key.strip() if api_key is not None else None
        self._max_results = max_results
        self._http_client = http_client or httpx.AsyncClient(
            transport=PublicNetworkAsyncHTTPTransport(
                proxy_url=configured_egress_proxy_url(),
                max_connections=4,
                max_keepalive_connections=2,
            ),
            timeout=httpx.Timeout(request_timeout_seconds),
            follow_redirects=False,
            trust_env=False,
        )
        self._owns_http_client = http_client is None

    @property
    def source_id(self) -> EntityId:
        return self._source_id

    async def aclose(self) -> None:
        """Close only the HTTP client created by this adapter."""
        if self._owns_http_client:
            await self._http_client.aclose()

    async def search(self, request: WebSearchRequest) -> WebSearchResponse:
        """Run one basic search and normalize only the fields required by Akin."""
        if request.max_results > self._max_results:
            raise ValueError("Requested Tavily result count exceeds the configured limit.")

        headers = {
            "Accept": _JSON_CONTENT_TYPE,
            "Content-Type": _JSON_CONTENT_TYPE,
            "User-Agent": _USER_AGENT,
        }
        if self._api_key is None:
            headers["X-Tavily-Access-Mode"] = "keyless"
        else:
            headers["Authorization"] = f"Bearer {self._api_key}"

        body: dict[str, object] = {
            "query": request.query,
            "topic": request.topic,
            "search_depth": "basic",
            "max_results": request.max_results,
            "include_answer": False,
            "include_raw_content": False,
            "include_images": False,
            "auto_parameters": False,
        }
        raw = await self._post_json(body, headers)
        raw_results = raw.get("results")
        if not isinstance(raw_results, list):
            raise WebSearchProviderFailure(
                code="TAVILY_RESPONSE_RESULTS_INVALID",
                operational_status=OperationalStatus.DEGRADED,
            )

        hits: list[WebSearchHit] = []
        seen_urls: set[str] = set()
        for raw_hit in cast(list[object], raw_results[: request.max_results]):
            hit = _mapping(raw_hit)
            if hit is None:
                continue
            title = _text(hit.get("title"), maximum=1000)
            url = _text(hit.get("url"), maximum=2048)
            content = _text(hit.get("content"), maximum=4000)
            if title is None or url is None or content is None:
                continue
            score_value = hit.get("score")
            score = (
                float(score_value)
                if isinstance(score_value, (int, float)) and not isinstance(score_value, bool)
                else None
            )
            try:
                normalized = WebSearchHit(
                    title=title,
                    url=url,
                    content=content,
                    score=score,
                    published_date=_text(hit.get("published_date"), maximum=80),
                )
            except TypeError, ValueError:
                continue
            if normalized.url in seen_urls:
                continue
            seen_urls.add(normalized.url)
            hits.append(normalized)

        credits_used = raw.get("credits_used")
        if isinstance(credits_used, bool) or not isinstance(credits_used, int) or credits_used < 0:
            credits_used = None

        return WebSearchResponse(
            source_id=self._source_id,
            provider_id=self.provider_id,
            query=request.query,
            retrieved_at=datetime.now(UTC),
            results=tuple(hits),
            credits_used=credits_used,
        )

    async def _post_json(
        self,
        body: Mapping[str, object],
        headers: Mapping[str, str],
    ) -> dict[str, object]:
        try:
            async with self._http_client.stream(
                "POST", _SEARCH_URL, json=body, headers=headers
            ) as response:
                if response.status_code in {401, 403}:
                    raise WebSearchProviderFailure(
                        code="TAVILY_AUTH_REQUIRED",
                        operational_status=OperationalStatus.AUTH_REQUIRED,
                    )
                if response.status_code == 429:
                    raise WebSearchProviderFailure(
                        code="TAVILY_RATE_LIMITED",
                        operational_status=OperationalStatus.RATE_LIMITED,
                    )
                if response.status_code >= 500:
                    raise WebSearchProviderFailure(
                        code="TAVILY_UPSTREAM_UNAVAILABLE",
                        operational_status=OperationalStatus.UNAVAILABLE,
                    )
                if response.status_code >= 400:
                    raise WebSearchProviderFailure(
                        code="TAVILY_REQUEST_REJECTED",
                        operational_status=OperationalStatus.DEGRADED,
                    )

                media_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if media_type != _JSON_CONTENT_TYPE:
                    raise WebSearchProviderFailure(
                        code="TAVILY_CONTENT_TYPE_INVALID",
                        operational_status=OperationalStatus.DEGRADED,
                    )
                length_header = response.headers.get("content-length")
                if length_header is not None:
                    try:
                        declared_length = int(length_header)
                    except ValueError as error:
                        raise WebSearchProviderFailure(
                            code="TAVILY_CONTENT_LENGTH_INVALID",
                            operational_status=OperationalStatus.DEGRADED,
                        ) from error
                    if declared_length < 0 or declared_length > _MAX_RESPONSE_BYTES:
                        raise WebSearchProviderFailure(
                            code="TAVILY_RESPONSE_TOO_LARGE",
                            operational_status=OperationalStatus.DEGRADED,
                        )

                content = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32 * 1024):
                    content.extend(chunk)
                    if len(content) > _MAX_RESPONSE_BYTES:
                        raise WebSearchProviderFailure(
                            code="TAVILY_RESPONSE_TOO_LARGE",
                            operational_status=OperationalStatus.DEGRADED,
                        )
        except WebSearchProviderFailure:
            raise
        except httpx.RequestError as error:
            raise WebSearchProviderFailure(
                code="TAVILY_TRANSPORT_UNAVAILABLE",
                operational_status=OperationalStatus.UNAVAILABLE,
            ) from error

        if not content:
            raise WebSearchProviderFailure(
                code="TAVILY_RESPONSE_EMPTY",
                operational_status=OperationalStatus.DEGRADED,
            )
        try:
            decoded = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise WebSearchProviderFailure(
                code="TAVILY_JSON_INVALID",
                operational_status=OperationalStatus.DEGRADED,
            ) from error
        payload = _mapping(decoded)
        if payload is None:
            raise WebSearchProviderFailure(
                code="TAVILY_RESPONSE_SHAPE_INVALID",
                operational_status=OperationalStatus.DEGRADED,
            )
        return dict(payload)


__all__ = ["TavilySearchProvider"]
