"""Governed metadata-only connector for the World Bank Procurement Notice dataset."""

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

_API_URL = "https://datacatalogapi.worldbank.org/dexapps/fone/api/apiservice"
_DATASET_ID = "DS00979"
_RESOURCE_ID = "RS00909"
_JSON = "application/json"
_MAX_BYTES = 5 * 1024 * 1024
_MAX_PAGE_SIZE = 100
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (World Bank public procurement dataset client)"
_ATTRIBUTION = "Source : World Bank Group, Procurement Notice dataset (CC BY 4.0)."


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
    for pattern in ("%d-%b-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, pattern).date()
        except ValueError:
            continue
    return None


def _list(value: object, maximum: int = 30) -> list[str]:
    raw = _text(value, 5000)
    if raw is None:
        return []
    return list(dict.fromkeys(part.strip() for part in raw.split(";")[:maximum] if part.strip()))


def _notice_url(value: object) -> str | None:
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
        or parts.hostname != "projects.worldbank.org"
        or not parts.path.startswith("/en/projects-operations/procurement-detail/")
    ):
        return None
    return normalized


class WorldBankProcurementApiConnector:
    """Fetch bounded World Bank procurement metadata, never linked tender documents."""

    connector_id = "world-bank-procurement-notice-api-v1"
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
        request_timeout_seconds: float = 15.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_PAGE_SIZE:
            raise ValueError("World Bank result limit must be between 1 and 100.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("World Bank timeout must be between 0 and 30 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected World Bank HTTP clients must disable redirects.")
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
        value = {
            "connector": self.connector_id,
            "version": 1,
            "keyword": request.keyword,
            "limit": min(request.limit, self._max_results),
            "query_id": str(request.query_id) if request.query_id else None,
            "cursor_scope_id": str(request.cursor_scope_id) if request.cursor_scope_id else None,
        }
        return hashlib.sha256(
            json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    async def check_health(self) -> ConnectorHealthResult:
        payload, size, checked = await self._fetch(offset=0, limit=1)
        self._validate(payload)
        return ConnectorHealthResult(checked_at=checked, content_type=_JSON, bytes_received=size)

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        limit = min(request.limit, self._max_results, _MAX_PAGE_SIZE)
        payload, size, retrieved = await self._fetch(offset=request.start_record_num, limit=limit)
        rows, total = self._validate(payload)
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
                        str(metadata.get("project") or ""),
                        str(metadata.get("country") or ""),
                        " ".join(metadata.get("sectors") or []),
                    ]
                ).casefold()
                if request.keyword.casefold() not in haystack:
                    continue
            seen.add(external_id)
            ids.append(external_id)
            items.append(item)
        next_offset = request.start_record_num + len(rows)
        next_start = next_offset if next_offset < total and rows else 0
        fingerprint = hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()
        pagination = ConnectorPagination(
            query_fingerprint=self.discovery_cursor_key(request),
            expected_start_record_num=request.start_record_num,
            page_start_record_num=request.start_record_num,
            next_start_record_num=next_start,
            total_results=total,
            page_size=len(rows),
            page_fingerprint=fingerprint,
        )
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved,
            content_type=_JSON,
            bytes_received=size,
            items=tuple(items),
            pagination=pagination,
        )

    async def _fetch(self, *, offset: int, limit: int) -> tuple[dict[str, object], int, datetime]:
        params = {
            "datasetId": _DATASET_ID,
            "resourceId": _RESOURCE_ID,
            "top": str(limit),
            "skip": str(offset),
            "type": "json",
        }
        headers = {
            "Accept": "application/json, text/plain, */*",
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
            ),
            "Referer": "https://financesone.worldbank.org/",
        }
        try:
            async with self._client.stream(
                "GET", _API_URL, params=params, headers=headers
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
                    raise self._failure("WORLD_BANK_HTTP_REJECTED", status) from exc
                media = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if media != _JSON:
                    raise self._failure(
                        "WORLD_BANK_CONTENT_TYPE_MISMATCH", OperationalStatus.DEGRADED
                    )
                length = response.headers.get("content-length")
                if length is not None and (not length.isdigit() or int(length) > _MAX_BYTES):
                    raise self._failure("WORLD_BANK_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED)
                body = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32768):
                    body.extend(chunk)
                    if len(body) > _MAX_BYTES:
                        raise self._failure(
                            "WORLD_BANK_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED
                        )
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as exc:
            raise self._failure(
                "WORLD_BANK_TRANSPORT_UNAVAILABLE", OperationalStatus.UNAVAILABLE
            ) from exc
        try:
            decoded = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise self._failure("WORLD_BANK_JSON_INVALID", OperationalStatus.DEGRADED) from exc
        if not isinstance(decoded, dict):
            raise self._failure("WORLD_BANK_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED)
        return cast(dict[str, object], decoded), len(body), datetime.now(UTC)

    @staticmethod
    def _validate(payload: dict[str, object]) -> tuple[list[object], int]:
        rows, total = payload.get("data"), payload.get("count")
        if (
            not isinstance(rows, list)
            or isinstance(total, bool)
            or not isinstance(total, int)
            or total < 0
        ):
            raise WorldBankProcurementApiConnector._failure(
                "WORLD_BANK_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED
            )
        if len(rows) > _MAX_PAGE_SIZE:
            raise WorldBankProcurementApiConnector._failure(
                "WORLD_BANK_PAGE_SIZE_EXCEEDED", OperationalStatus.DEGRADED
            )
        return cast(list[object], rows), total

    def _to_source_item(
        self, row: Mapping[str, object], retrieved: datetime, request: ConnectorDiscoveryRequest
    ) -> SourceItem | None:
        identifier = row.get("id")
        if isinstance(identifier, bool) or not isinstance(identifier, int) or identifier < 1:
            return None
        title = _text(row.get("bid_description"), 500) or _text(row.get("notice_type"), 300)
        url = _notice_url(row.get("url"))
        if title is None or url is None:
            return None
        project = _text(row.get("project_name"), 400)
        country = _text(row.get("country_name"), 120)
        country_code = _text(row.get("country_code"), 3)
        deadline = _date(row.get("deadline_date"))
        published = _date(row.get("publication_date"))
        sectors = _list(row.get("sector"))
        metadata: dict[str, object] = {
            "provider": "World Bank Group",
            "dataset": "Procurement Notice",
            "collection": "tenders",
            "source_category": "procurement",
            "dataset_id": _DATASET_ID,
            "registry_license": "CC BY 4.0",
            "notice_id": str(identifier),
            "notice_type": _text(row.get("notice_type"), 120),
            "project": project,
            "project_id": _text(row.get("project_id"), 80),
            "country": country,
            "country_code": country_code,
            "region": _text(row.get("region"), 160),
            "procurement_category": _text(row.get("procurement_category"), 160),
            "procurement_method": _text(row.get("procurement_method"), 200),
            "sectors": sectors,
            "publication_date": published.isoformat() if published else None,
            "deadline": deadline.isoformat() if deadline else None,
            "world_bank_notice_url": url,
            "required_attribution": _ATTRIBUTION,
            "data_limitations": [
                "Métadonnées du jeu de données World Bank sous CC BY 4.0 uniquement.",
                "Les documents liés et contenus de contributeurs tiers ne sont pas copiés.",
                "Le pays décrit le lieu du marché, pas l'éligibilité d'un candidat ou fournisseur.",
            ],
        }
        snippet = json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        fingerprint = hashlib.sha256(snippet.encode()).hexdigest()
        missing = frozenset(
            key
            for key, value in (
                ("project", project),
                ("country", country),
                ("country_code", country_code),
                ("deadline", deadline),
                ("publication_date", published),
                ("procurement_method", metadata["procurement_method"]),
            )
            if value is None or value == []
        )
        provenance = SourceProvenance(
            source_id=self._source_id,
            connector_id=self.connector_id,
            original_url=url,
            retrieved_at=retrieved,
            query_id=request.query_id,
            job_id=request.job_id,
        )
        return SourceItem.create(
            identity=SourceIdentity(
                source_id=self._source_id, external_item_id=str(identifier), canonical_url=url
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=snippet,
            normalized_text=None,
            author_label="World Bank Group",
            content_type=_JSON,
            published_at=published,
            source_updated_at=None,
            completeness=CompletenessAssessment(
                missing_fields=missing,
                limitations=(
                    "world_bank_procurement_dataset_metadata_only",
                    "cc_by_4_0_attribution_required",
                    "no_tender_documents_or_third_party_media_retained",
                ),
            ),
        )

    @staticmethod
    def _failure(code: str, status: OperationalStatus) -> SourceConnectorFailure:
        return SourceConnectorFailure(code=code, operational_status=status)


__all__ = ["WorldBankProcurementApiConnector"]
