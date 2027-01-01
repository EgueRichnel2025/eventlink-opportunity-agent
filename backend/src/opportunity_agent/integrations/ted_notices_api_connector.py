"""Governed metadata-only connector for TED's anonymous Search API v3."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from datetime import UTC, date, datetime, timedelta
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

_API_URL = "https://api.ted.europa.eu/v3/notices/search"
_JSON = "application/json"
_MAX_BYTES = 8 * 1024 * 1024
_MAX_PAGE_SIZE = 100
_NOTICE_TYPES = "cn-standard cn-social cn-desg pin-cfc-standard pin-cfc-social"
_FIELDS = [
    "publication-number",
    "notice-title",
    "buyer-name",
    "buyer-country",
    "notice-type",
    "publication-date",
    "deadline-receipt-tender-date-lot",
    "classification-cpv",
]
_ATTRIBUTION = "Source : TED, Tenders Electronic Daily — Official Journal of the European Union."
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (TED public Search API client)"


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, maximum: int = 500) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized[:maximum] or None


def _localized(value: object, *, maximum: int = 500) -> tuple[str | None, str | None]:
    mapping = _mapping(value)
    if mapping is None:
        return _text(value, maximum), None
    for language in ("fra", "eng", "deu", "spa", "ita", "por"):
        candidate = mapping.get(language)
        if isinstance(candidate, list):
            items = [_text(item, maximum) for item in cast(list[object], candidate)]
            text = next((item for item in items if item), None)
        else:
            text = _text(candidate, maximum)
        if text:
            return text, language
    for language, candidate in mapping.items():
        text = _text(candidate, maximum)
        if text:
            return text, str(language)
    return None, None


def _strings(value: object, maximum: int = 30) -> list[str]:
    if not isinstance(value, list):
        return []
    return list(
        dict.fromkeys(
            text
            for raw in cast(list[object], value)[:maximum]
            if (text := _text(raw, 120)) is not None
        )
    )


def _date(value: object) -> date | None:
    raw = _text(value, 80)
    if raw is None:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def _notice_url(publication_number: str) -> str:
    return f"https://ted.europa.eu/en/notice/-/detail/{publication_number}"


def _external_ted_url(value: str) -> bool:
    try:
        normalized = canonicalize_http_url(value)
        parts = urlsplit(normalized)
    except InvalidValueObject, ValueError:
        return False
    return parts.scheme == "https" and parts.hostname == "ted.europa.eu"


class TedNoticesApiConnector:
    """Read only current contract-notice metadata; do not download XML/PDF attachments."""

    connector_id = "ted-public-notices-search-api-v3"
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
        max_results_per_discovery: int = 100,
        request_timeout_seconds: float = 20.0,
        lookback_days: int = 30,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_PAGE_SIZE:
            raise ValueError("TED result limit must be between 1 and 100.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("TED timeout must be between 0 and 30 seconds.")
        if not 1 <= lookback_days <= 90:
            raise ValueError("TED lookback must be between 1 and 90 days.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected TED HTTP clients must disable redirects.")
        self._source_id = source_id
        self._max_results = max_results_per_discovery
        self._lookback_days = lookback_days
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

    def _query(self) -> str:
        since = (datetime.now(UTC).date() - timedelta(days=self._lookback_days)).strftime("%Y%m%d")
        return f"publication-date>={since} AND notice-type IN ({_NOTICE_TYPES})"

    def discovery_cursor_key(self, request: ConnectorDiscoveryRequest) -> str:
        value = {
            "connector": self.connector_id,
            "version": 1,
            "query": self._query(),
            "keyword": request.keyword,
            "query_id": str(request.query_id) if request.query_id else None,
            "cursor_scope_id": str(request.cursor_scope_id) if request.cursor_scope_id else None,
        }
        return hashlib.sha256(
            json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    async def check_health(self) -> ConnectorHealthResult:
        payload, size, checked = await self._fetch(limit=1, cursor=None)
        self._validate(payload)
        return ConnectorHealthResult(checked_at=checked, content_type=_JSON, bytes_received=size)

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        if request.start_record_num != 0:
            raise self._failure("TED_OFFSET_NOT_SUPPORTED", OperationalStatus.DEGRADED)
        limit = min(request.limit, self._max_results, _MAX_PAGE_SIZE)
        payload, size, retrieved = await self._fetch(limit=limit, cursor=request.cursor_token)
        rows, next_cursor = self._validate(payload)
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
                        str(metadata.get("buyer") or ""),
                        " ".join(metadata.get("cpv") or []),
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
        self, *, limit: int, cursor: str | None
    ) -> tuple[dict[str, object], int, datetime]:
        body: dict[str, object] = {
            "query": self._query(),
            "fields": _FIELDS,
            "limit": limit,
            "scope": "ACTIVE",
            "paginationMode": "ITERATION",
            "onlyLatestVersions": True,
            "checkQuerySyntax": False,
        }
        if cursor is not None:
            body["iterationNextToken"] = cursor
        try:
            async with self._client.stream(
                "POST",
                _API_URL,
                json=body,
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
                    raise self._failure("TED_HTTP_REJECTED", status) from exc
                media = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if media != _JSON:
                    raise self._failure("TED_CONTENT_TYPE_MISMATCH", OperationalStatus.DEGRADED)
                length = response.headers.get("content-length")
                if length is not None and (not length.isdigit() or int(length) > _MAX_BYTES):
                    raise self._failure("TED_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED)
                body_bytes = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32768):
                    body_bytes.extend(chunk)
                    if len(body_bytes) > _MAX_BYTES:
                        raise self._failure("TED_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED)
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as exc:
            raise self._failure("TED_TRANSPORT_UNAVAILABLE", OperationalStatus.UNAVAILABLE) from exc
        try:
            decoded = json.loads(body_bytes)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise self._failure("TED_JSON_INVALID", OperationalStatus.DEGRADED) from exc
        if not isinstance(decoded, dict):
            raise self._failure("TED_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED)
        return cast(dict[str, object], decoded), len(body_bytes), datetime.now(UTC)

    @staticmethod
    def _validate(payload: dict[str, object]) -> tuple[list[object], str | None]:
        rows = payload.get("notices")
        next_cursor = _text(payload.get("iterationNextToken"), 4096)
        if not isinstance(rows, list):
            raise TedNoticesApiConnector._failure("TED_NOTICES_INVALID", OperationalStatus.DEGRADED)
        if payload.get("timedOut") is True:
            raise TedNoticesApiConnector._failure(
                "TED_QUERY_TIMED_OUT", OperationalStatus.UNAVAILABLE
            )
        if len(rows) > _MAX_PAGE_SIZE:
            raise TedNoticesApiConnector._failure(
                "TED_PAGE_SIZE_EXCEEDED", OperationalStatus.DEGRADED
            )
        return cast(list[object], rows), next_cursor

    def _to_source_item(
        self, row: Mapping[str, object], retrieved: datetime, request: ConnectorDiscoveryRequest
    ) -> SourceItem | None:
        publication_number = _text(row.get("publication-number"), 40)
        if publication_number is None or not re.fullmatch(r"\d{3,8}-\d{4}", publication_number):
            return None
        title, title_language = _localized(row.get("notice-title"), maximum=500)
        buyer, buyer_language = _localized(row.get("buyer-name"), maximum=300)
        if title is None:
            return None
        listing_url = _notice_url(publication_number)
        if not _external_ted_url(listing_url):
            return None
        raw_deadlines = row.get("deadline-receipt-tender-date-lot")
        deadline_dates = sorted(
            {
                parsed.isoformat()
                for raw in (raw_deadlines if isinstance(raw_deadlines, list) else [])
                if (parsed := _date(raw)) is not None
            }
        )
        deadline = deadline_dates[0] if len(deadline_dates) == 1 else None
        publication_date = _date(row.get("publication-date"))
        buyer_countries = _strings(row.get("buyer-country"), maximum=10)
        cpv = _strings(row.get("classification-cpv"), maximum=50)
        notice_type = _text(row.get("notice-type"), 80)
        metadata: dict[str, object] = {
            "provider": "TED",
            "collection": "tenders",
            "source_category": "tender",
            "registry_license": (
                "CC0 metadata; published OJ S notices reusable unless otherwise indicated"
            ),
            "publication_number": publication_number,
            "notice_type": notice_type,
            "buyer": buyer,
            "buyer_language": buyer_language,
            "buyer_countries": buyer_countries,
            "title_language": title_language,
            "publication_date": publication_date.isoformat() if publication_date else None,
            "deadlines": deadline_dates,
            "deadline": deadline,
            "cpv": cpv,
            "ted_listing_url": listing_url,
            "required_attribution": _ATTRIBUTION,
            "data_limitations": [
                (
                    "Métadonnées structurées d'avis TED uniquement ; "
                    "aucune pièce jointe XML/PDF téléchargée."
                ),
                (
                    "Les délais par lot sont conservés ; aucun délai unique "
                    "n'est déduit s'ils diffèrent."
                ),
                (
                    "Les avis de tiers et contenus signalés comme exclus "
                    "conservent leurs droits propres."
                ),
            ],
        }
        snippet = json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        fingerprint = hashlib.sha256(snippet.encode()).hexdigest()
        missing = frozenset(
            key
            for key, value in (
                ("buyer", buyer),
                ("buyer_countries", buyer_countries),
                ("publication_date", publication_date),
                ("deadline", deadline),
                ("cpv", cpv),
                ("notice_type", notice_type),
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
                source_id=self._source_id,
                external_item_id=publication_number,
                canonical_url=listing_url,
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=snippet,
            normalized_text=None,
            author_label="TED / Publications Office of the European Union",
            content_type=_JSON,
            published_at=publication_date,
            source_updated_at=None,
            completeness=CompletenessAssessment(
                missing_fields=missing,
                limitations=(
                    "ted_structured_notice_metadata_only",
                    "official_notice_link_and_attribution_required",
                    "no_xml_pdf_or_third_party_media_retained",
                ),
            ),
        )

    @staticmethod
    def _failure(code: str, status: OperationalStatus) -> SourceConnectorFailure:
        return SourceConnectorFailure(code=code, operational_status=status)


__all__ = ["TedNoticesApiConnector"]
