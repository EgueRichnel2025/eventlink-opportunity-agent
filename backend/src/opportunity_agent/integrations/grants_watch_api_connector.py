"""Governed metadata-only connector for the public Grants.watch Funding API v2."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import cast
from urllib.parse import urlsplit

import httpx

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
    ConnectorDiscoveryResult,
    ConnectorHealthResult,
    ConnectorPagination,
)
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)
from opportunity_agent.domain.source_items.entities.source_item import (
    CompletenessAssessment,
    SourceItem,
)
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    SourceIdentity,
    canonicalize_http_url,
)
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.common.http.public_network_transport import (
    PublicNetworkAsyncHTTPTransport,
    configured_egress_proxy_url,
)

_API_URL = "https://grants.watch/api/v2/opportunities"
_JSON = "application/json"
_MAX_BYTES = 2 * 1024 * 1024
_MAX_PAGE_SIZE = 100
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (Grants.watch public API client)"
_ATTRIBUTION = (
    "Funding registry data: Grants.watch (CC BY 4.0). "
    "Consultez aussi la source originale liée à chaque fiche."
)


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, maximum: int = 500) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized[:maximum] or None


def _date(value: object) -> date | None:
    raw = _text(value, 40)
    if raw is None:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def _strings(value: object, *, maximum: int = 20, item_length: int = 300) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for raw in cast(list[object], value)[:maximum]:
        item = _text(raw, item_length)
        if item and item not in result:
            result.append(item)
    return result


def _trusted_grants_url(value: object, *, path_prefix: str) -> str | None:
    raw = _text(value, 1200)
    if raw is None:
        return None
    try:
        normalized = canonicalize_http_url(raw)
        parts = urlsplit(normalized)
    except InvalidValueObject, ValueError:
        return None
    if (
        parts.scheme != "https"
        or parts.hostname not in {"grants.watch", "www.grants.watch"}
        or not parts.path.startswith(path_prefix)
    ):
        return None
    return normalized


def _external_https_url(value: object) -> str | None:
    """Keep external links clickable only when they are absolute HTTPS URLs."""
    raw = _text(value, 1200)
    if raw is None:
        return None
    try:
        normalized = canonicalize_http_url(raw)
        parts = urlsplit(normalized)
    except InvalidValueObject, ValueError:
        return None
    return normalized if parts.scheme == "https" and parts.hostname else None


class GrantsWatchApiConnector:
    """Read public registry metadata only; never copy original funder descriptions.

    The API registry fields are CC BY 4.0. Underlying source records retain their
    own terms, so this adapter stores only Grants.watch's normalized metadata and
    its source/apply URLs, not source-page prose or linked documents.
    """

    connector_id = "grants-watch-funding-api-v2"
    access_method = SourceAccessMethod.OFFICIAL_API
    content_type = _JSON
    supports_keyword_discovery = True
    health_operation = SourceOperation.CHECK_HEALTH
    health_purpose = "source_health_monitoring"
    discovery_required_operations: tuple[SourceOperation, ...] = ()

    def __init__(
        self,
        *,
        source_id: EntityId,
        max_results_per_discovery: int = 50,
        request_timeout_seconds: float = 15.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_PAGE_SIZE:
            raise ValueError("Grants.watch result limit must be between 1 and 100.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("Grants.watch timeout must be between 0 and 30 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected Grants.watch HTTP clients must disable redirects.")
        self._source_id = source_id
        self._max_results = max_results_per_discovery
        self._client = http_client or httpx.AsyncClient(
            transport=PublicNetworkAsyncHTTPTransport(
                proxy_url=configured_egress_proxy_url(),
                max_connections=2,
                max_keepalive_connections=1,
            ),
            timeout=httpx.Timeout(request_timeout_seconds),
            follow_redirects=False,
            trust_env=False,
        )
        self._owns_client = http_client is None

    @property
    def source_id(self) -> EntityId:
        return self._source_id

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    def discovery_cursor_key(self, request: ConnectorDiscoveryRequest) -> str:
        payload = {
            "connector": self.connector_id,
            "version": 1,
            "keyword": request.keyword,
            "query_id": str(request.query_id) if request.query_id else None,
            "cursor_scope_id": str(request.cursor_scope_id) if request.cursor_scope_id else None,
        }
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    async def check_health(self) -> ConnectorHealthResult:
        payload, size, checked = await self._fetch(limit=1)
        self._validate_payload(payload)
        return ConnectorHealthResult(checked_at=checked, content_type=_JSON, bytes_received=size)

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        if request.start_record_num != 0:
            raise self._failure("GRANTS_WATCH_OFFSET_NOT_SUPPORTED", OperationalStatus.DEGRADED)
        limit = min(request.limit, self._max_results, _MAX_PAGE_SIZE)
        payload, size, retrieved = await self._fetch(limit=limit, cursor=request.cursor_token)
        rows, meta = self._validate_payload(payload)
        snapshot = _text(meta.get("snapshot"), 200)
        next_cursor = _text(meta.get("next_cursor"), 4096)
        if meta.get("next_cursor") is not None and next_cursor is None:
            raise self._failure("GRANTS_WATCH_CURSOR_INVALID", OperationalStatus.DEGRADED)
        total = meta.get("total")
        if isinstance(total, bool) or not isinstance(total, int) or total < 0:
            raise self._failure("GRANTS_WATCH_TOTAL_INVALID", OperationalStatus.DEGRADED)
        if not snapshot:
            raise self._failure("GRANTS_WATCH_SNAPSHOT_MISSING", OperationalStatus.DEGRADED)

        items: list[SourceItem] = []
        ids: list[str] = []
        seen: set[str] = set()
        for raw in rows:
            row = _mapping(raw)
            if row is None:
                continue
            item = self._to_source_item(row, retrieved, request)
            if item is None:
                continue
            external_id = item.identity.external_item_id
            if external_id is None or external_id in seen:
                continue
            if request.keyword:
                metadata = json.loads(item.snippet or "{}")
                haystack = " ".join(
                    [
                        item.title or "",
                        str(metadata.get("funder") or ""),
                        " ".join(metadata.get("topics") or []),
                    ]
                ).casefold()
                if request.keyword.casefold() not in haystack:
                    continue
            seen.add(external_id)
            ids.append(external_id)
            items.append(item)

        fingerprint = hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()
        pagination = ConnectorPagination(
            query_fingerprint=self.discovery_cursor_key(request),
            expected_start_record_num=0,
            page_start_record_num=0,
            next_start_record_num=0,
            total_results=0,
            page_size=len(rows),
            page_fingerprint=fingerprint,
            uses_opaque_cursor=True,
            expected_cursor_token=request.cursor_token,
            next_cursor_token=next_cursor,
        )
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved,
            content_type=_JSON,
            bytes_received=size,
            items=tuple(items),
            pagination=pagination,
        )

    async def _fetch(
        self, *, limit: int, cursor: str | None = None
    ) -> tuple[dict[str, object], int, datetime]:
        params: dict[str, str | int] = {"limit": limit}
        if cursor is not None:
            params["cursor"] = cursor
        try:
            async with self._client.stream(
                "GET",
                _API_URL,
                params=params,
                headers={"Accept": _JSON, "User-Agent": _USER_AGENT},
            ) as response:
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError as exc:
                    status = (
                        OperationalStatus.RATE_LIMITED
                        if response.status_code == 429
                        else (
                            OperationalStatus.UNAVAILABLE
                            if response.status_code >= 500
                            else OperationalStatus.DEGRADED
                        )
                    )
                    raise self._failure("GRANTS_WATCH_HTTP_REJECTED", status) from exc
                media = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if media != _JSON:
                    raise self._failure(
                        "GRANTS_WATCH_CONTENT_TYPE_MISMATCH", OperationalStatus.DEGRADED
                    )
                length = response.headers.get("content-length")
                if length is not None and (not length.isdigit() or int(length) > _MAX_BYTES):
                    raise self._failure(
                        "GRANTS_WATCH_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED
                    )
                body = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32768):
                    body.extend(chunk)
                    if len(body) > _MAX_BYTES:
                        raise self._failure(
                            "GRANTS_WATCH_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED
                        )
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as exc:
            raise self._failure(
                "GRANTS_WATCH_TRANSPORT_UNAVAILABLE", OperationalStatus.UNAVAILABLE
            ) from exc
        try:
            decoded = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise self._failure("GRANTS_WATCH_JSON_INVALID", OperationalStatus.DEGRADED) from exc
        if not isinstance(decoded, dict):
            raise self._failure("GRANTS_WATCH_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED)
        return cast(dict[str, object], decoded), len(body), datetime.now(UTC)

    @staticmethod
    def _validate_payload(payload: dict[str, object]) -> tuple[list[object], Mapping[str, object]]:
        data, meta = payload.get("data"), _mapping(payload.get("meta"))
        if not isinstance(data, list) or meta is None:
            raise GrantsWatchApiConnector._failure(
                "GRANTS_WATCH_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED
            )
        return cast(list[object], data), meta

    def _to_source_item(
        self, row: Mapping[str, object], retrieved: datetime, request: ConnectorDiscoveryRequest
    ) -> SourceItem | None:
        external_id = _text(row.get("id"), 200)
        program = _text(row.get("program_name"), 300)
        round_name = _text(row.get("round_name"), 300)
        funder = _text(row.get("org_name"), 300)
        listing_url = _trusted_grants_url(
            "https://grants.watch" + _text(row.get("href"), 800)
            if (_text(row.get("href"), 800) or "").startswith("/")
            else row.get("href"),
            path_prefix="/programs/",
        )
        if not external_id or not program or not listing_url:
            return None
        source_url = _external_https_url(row.get("source"))
        apply_url = _external_https_url(row.get("apply_url"))
        opens, closes = _date(row.get("opens")), _date(row.get("closes"))
        topics = _strings(row.get("wires"), maximum=20, item_length=80)
        eligibility = _strings(row.get("eligibility"), maximum=20, item_length=500)
        geography = _strings(row.get("geography"), maximum=20, item_length=300)
        metadata: dict[str, object] = {
            "provider": "Grants.watch",
            "collection": "funding_calls",
            "registry_license": "CC BY 4.0",
            "registry_record_id": external_id,
            "program": _text(row.get("program"), 200),
            "program_name": program,
            "round_name": round_name,
            "funder": funder,
            "funding_size": _text(row.get("size"), 300),
            "award_amount_text": _text(row.get("size"), 300),
            "award_ceiling": _text(row.get("size"), 300),
            "opens": opens.isoformat() if opens else None,
            "closes": closes.isoformat() if closes else None,
            "date_basis": _text(row.get("basis"), 80),
            "topics": topics,
            "eligibility": eligibility,
            "geography": geography,
            "eligibility_is_personalized": row.get("eligibility_is_personalized")
            if isinstance(row.get("eligibility_is_personalized"), bool)
            else None,
            "application_url": apply_url,
            "original_source_url": source_url,
            "grants_watch_url": listing_url,
            "required_attribution": _ATTRIBUTION,
            "data_limitations": [
                "Les champs proviennent du registre Grants.watch sous CC BY 4.0.",
                "Les textes des pages sources, pièces jointes et médias tiers ne sont pas copiés.",
                (
                    "Les champs absents restent inconnus ; vérifier les conditions "
                    "sur la source originale."
                ),
            ],
        }
        snippet = json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        fingerprint = hashlib.sha256(snippet.encode()).hexdigest()
        missing = frozenset(
            field
            for field, value in (
                ("funder", funder),
                ("round_name", round_name),
                ("funding_size", metadata["funding_size"]),
                ("opens", opens),
                ("closes", closes),
                ("eligibility", eligibility),
                ("geography", geography),
                ("application_url", apply_url),
                ("original_source_url", source_url),
            )
            if value is None or value == []
        )
        provenance = SourceProvenance(
            source_id=self._source_id,
            connector_id=self.connector_id,
            original_url=listing_url,
            retrieved_at=retrieved,
            query_id=request.query_id,
            job_id=request.job_id,
        )
        return SourceItem.create(
            identity=SourceIdentity(
                source_id=self._source_id, external_item_id=external_id, canonical_url=listing_url
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=f"{program} — {round_name}" if round_name else program,
            snippet=snippet,
            normalized_text=None,
            author_label="Grants.watch",
            content_type=_JSON,
            published_at=None,
            source_updated_at=None,
            completeness=CompletenessAssessment(
                missing_fields=missing,
                limitations=(
                    "grants_watch_registry_metadata_only",
                    "cc_by_4_0_attribution_required",
                    "no_original_source_text_or_media_retained",
                ),
            ),
        )

    @staticmethod
    def _failure(code: str, status: OperationalStatus) -> SourceConnectorFailure:
        return SourceConnectorFailure(code=code, operational_status=status)


__all__ = ["GrantsWatchApiConnector"]
