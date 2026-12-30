"""Governed X API v2 recent-search adapter with bounded transient results."""

from __future__ import annotations

import json
import re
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

_SEARCH_URL = "https://api.x.com/2/tweets/search/recent"
_JSON_CONTENT_TYPE = "application/json"
_MAX_RESPONSE_BYTES = 2 * 1024 * 1024
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (X API v2 recent-search adapter)"
_POST_ID = re.compile(r"^[0-9]{1,30}$")
_MIN_API_RESULTS = 10


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, *, maximum: int) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    if not normalized:
        return None
    return normalized[:maximum]


class XRecentSearchProvider:
    """Search public X posts from the last seven days without persisting them.

    X requires Recent Search requests to ask for at least 10 posts. When Akin asks
    for fewer, the provider still requests 10 upstream and returns only the
    requested number; billing is based on posts returned by X, not posts displayed
    by Akin. The configured cap therefore controls the maximum upstream read cost.
    """

    provider_id = "x-recent-search-v2"
    access_method = SourceAccessMethod.SEARCH_PROVIDER
    content_type = _JSON_CONTENT_TYPE

    def __init__(
        self,
        *,
        source_id: EntityId,
        bearer_token: str,
        request_timeout_seconds: float = 12.0,
        max_results: int = 10,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not bearer_token.strip():
            raise ValueError("X API bearer token cannot be blank.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("X API timeout must be between 0 and 30 seconds.")
        if type(max_results) is not int or not _MIN_API_RESULTS <= max_results <= 20:
            raise ValueError("X API result limit must be between 10 and 20.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected X API HTTP clients must disable redirects.")

        self._source_id = source_id
        self._bearer_token = bearer_token.strip()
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
        """Fetch one Recent Search page and return at most the requested hits."""
        api_limit = max(_MIN_API_RESULTS, request.max_results)
        if api_limit > self._max_results:
            raise ValueError("Requested X API result count exceeds the configured limit.")

        params = {
            "query": request.query,
            "max_results": str(api_limit),
            "tweet.fields": "created_at",
        }
        raw = await self._get_json(params)
        raw_posts_value = raw.get("data")
        if raw_posts_value is None:
            meta = _mapping(raw.get("meta"))
            if meta is not None and meta.get("result_count") == 0:
                raw_posts: list[object] = []
            else:
                raise WebSearchProviderFailure(
                    code="X_API_RESPONSE_DATA_INVALID",
                    operational_status=OperationalStatus.DEGRADED,
                )
        elif isinstance(raw_posts_value, list):
            raw_posts = cast(list[object], raw_posts_value)
        else:
            raise WebSearchProviderFailure(
                code="X_API_RESPONSE_DATA_INVALID",
                operational_status=OperationalStatus.DEGRADED,
            )

        hits: list[WebSearchHit] = []
        seen_ids: set[str] = set()
        for raw_post in raw_posts[:api_limit]:
            post = _mapping(raw_post)
            if post is None:
                continue
            post_id = _text(post.get("id"), maximum=30)
            content = _text(post.get("text"), maximum=4000)
            if post_id is None or content is None or _POST_ID.fullmatch(post_id) is None:
                continue
            if post_id in seen_ids:
                continue
            seen_ids.add(post_id)

            try:
                hit = WebSearchHit(
                    title="Publication sur X",
                    url=f"https://x.com/i/web/status/{post_id}",
                    content=content,
                    published_date=_text(post.get("created_at"), maximum=80),
                )
            except TypeError, ValueError:
                continue
            hits.append(hit)
            if len(hits) >= request.max_results:
                break

        return WebSearchResponse(
            source_id=self._source_id,
            provider_id=self.provider_id,
            query=request.query,
            retrieved_at=datetime.now(UTC),
            results=tuple(hits),
            # X bills Post reads per post returned by the API, before Akin truncation.
            credits_used=min(len(raw_posts), api_limit),
        )

    async def _get_json(self, params: Mapping[str, str]) -> dict[str, object]:
        headers = {
            "Accept": _JSON_CONTENT_TYPE,
            "Authorization": f"Bearer {self._bearer_token}",
            "User-Agent": _USER_AGENT,
        }
        try:
            async with self._http_client.stream(
                "GET", _SEARCH_URL, params=params, headers=headers
            ) as response:
                if response.status_code in {401, 403}:
                    raise WebSearchProviderFailure(
                        code="X_API_AUTH_REQUIRED",
                        operational_status=OperationalStatus.AUTH_REQUIRED,
                    )
                if response.status_code in {402, 429}:
                    raise WebSearchProviderFailure(
                        code=(
                            "X_API_CREDITS_EXHAUSTED"
                            if response.status_code == 402
                            else "X_API_RATE_LIMITED"
                        ),
                        operational_status=OperationalStatus.RATE_LIMITED,
                    )
                if response.status_code >= 500:
                    raise WebSearchProviderFailure(
                        code="X_API_UPSTREAM_UNAVAILABLE",
                        operational_status=OperationalStatus.UNAVAILABLE,
                    )
                if response.status_code >= 400:
                    raise WebSearchProviderFailure(
                        code="X_API_REQUEST_REJECTED",
                        operational_status=OperationalStatus.DEGRADED,
                    )

                media_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if media_type != _JSON_CONTENT_TYPE:
                    raise WebSearchProviderFailure(
                        code="X_API_CONTENT_TYPE_INVALID",
                        operational_status=OperationalStatus.DEGRADED,
                    )
                length_header = response.headers.get("content-length")
                if length_header is not None:
                    try:
                        declared_length = int(length_header)
                    except ValueError as error:
                        raise WebSearchProviderFailure(
                            code="X_API_CONTENT_LENGTH_INVALID",
                            operational_status=OperationalStatus.DEGRADED,
                        ) from error
                    if declared_length < 0 or declared_length > _MAX_RESPONSE_BYTES:
                        raise WebSearchProviderFailure(
                            code="X_API_RESPONSE_TOO_LARGE",
                            operational_status=OperationalStatus.DEGRADED,
                        )

                content = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32 * 1024):
                    content.extend(chunk)
                    if len(content) > _MAX_RESPONSE_BYTES:
                        raise WebSearchProviderFailure(
                            code="X_API_RESPONSE_TOO_LARGE",
                            operational_status=OperationalStatus.DEGRADED,
                        )
        except WebSearchProviderFailure:
            raise
        except httpx.RequestError as error:
            raise WebSearchProviderFailure(
                code="X_API_TRANSPORT_UNAVAILABLE",
                operational_status=OperationalStatus.UNAVAILABLE,
            ) from error

        if not content:
            raise WebSearchProviderFailure(
                code="X_API_RESPONSE_EMPTY",
                operational_status=OperationalStatus.DEGRADED,
            )
        try:
            decoded = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise WebSearchProviderFailure(
                code="X_API_JSON_INVALID",
                operational_status=OperationalStatus.DEGRADED,
            ) from error
        payload = _mapping(decoded)
        if payload is None:
            raise WebSearchProviderFailure(
                code="X_API_RESPONSE_SHAPE_INVALID",
                operational_status=OperationalStatus.DEGRADED,
            )
        return dict(payload)


__all__ = ["XRecentSearchProvider"]
