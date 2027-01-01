"""Governed, metadata-only connector for Remote OK's public jobs API."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import cast
from urllib.parse import urlsplit

import httpx

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
    ConnectorDiscoveryResult,
    ConnectorHealthResult,
)
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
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

_API_URL = "https://remoteok.com/api"
_JSON = "application/json"
_MAX_BYTES = 8 * 1024 * 1024
_MAX_ITEMS = 100
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (Remote OK public API integration)"
_ATTRIBUTION = "Source : Remote OK. Consultez l'annonce originale sur Remote OK avant de postuler."


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, maximum: int = 500) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized[:maximum] or None


def _url(value: object) -> str | None:
    raw = _text(value, 1000)
    if raw is None:
        return None
    try:
        parts = urlsplit(raw)
        if (
            parts.scheme.lower() != "https"
            or parts.hostname is None
            or parts.hostname.lower() not in {"remoteok.com", "www.remoteok.com"}
            or parts.username is not None
            or parts.password is not None
            or not parts.path.startswith("/remote-jobs/")
        ):
            return None
        normalized = canonicalize_http_url(raw)
    except ValueError:
        return None
    return (
        normalized
        if urlsplit(normalized).hostname in {"remoteok.com", "www.remoteok.com"}
        else None
    )


def _tags(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in cast(list[object], value)[:30]:
        tag = _text(item, 80)
        if tag and tag not in result:
            result.append(tag)
    return result


def _number(value: object) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(float(value)) or value <= 0:
        return None
    return value


def _date(value: object) -> datetime | None:
    raw = _text(value, 80)
    if raw is None:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(UTC)


class RemoteOkApiConnector:
    """Fetch at most the latest 100 records, preserving only structured metadata.

    The API's first array item carries mandatory attribution and logo restrictions.
    Descriptions and all logo fields are deliberately discarded. Salary currency
    and period are not inferred because the API does not provide them as fields.
    """

    connector_id = "remote-ok-public-jobs-api-v1"
    access_method = SourceAccessMethod.OFFICIAL_API
    content_type = _JSON
    supports_keyword_discovery = True
    health_operation = SourceOperation.DISCOVER
    health_purpose = "opportunity_discovery"
    discovery_required_operations: tuple[SourceOperation, ...] = ()

    def __init__(
        self,
        *,
        source_id: EntityId,
        max_results_per_discovery: int = 100,
        request_timeout_seconds: float = 15.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_ITEMS:
            raise ValueError("Remote OK result limit must be between 1 and 100.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("Remote OK timeout must be between 0 and 30 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected Remote OK clients must disable redirects.")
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
        payload, size, checked = await self._fetch()
        self._validate_envelope(payload)
        return ConnectorHealthResult(
            checked_at=checked, content_type=self.content_type, bytes_received=size
        )

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        if request.start_record_num != 0 or request.cursor_token is not None:
            raise self._failure("REMOTE_OK_PAGINATION_UNSUPPORTED", OperationalStatus.DEGRADED)
        if request.keyword is not None and len(request.keyword) < 2:
            raise self._failure("REMOTE_OK_KEYWORD_TOO_SHORT", OperationalStatus.DEGRADED)
        payload, size, retrieved = await self._fetch()
        records = self._validate_envelope(payload)
        items: list[SourceItem] = []
        seen: set[str] = set()
        keyword = request.keyword.casefold() if request.keyword else None
        for row in records:
            item = self._to_source_item(row, retrieved, request)
            if item is None:
                continue
            external_id = item.identity.external_item_id
            if external_id is None or external_id in seen:
                continue
            if keyword:
                metadata = json.loads(item.snippet or "{}")
                haystack = " ".join(
                    [
                        item.title,
                        str(metadata.get("employer") or ""),
                        str(metadata.get("location") or ""),
                        " ".join(metadata.get("tags") or []),
                    ]
                ).casefold()
                if keyword not in haystack:
                    continue
            seen.add(external_id)
            items.append(item)
            if len(items) >= min(request.limit, self._max_results):
                break
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved,
            content_type=self.content_type,
            bytes_received=size,
            items=tuple(items),
        )

    async def _fetch(self) -> tuple[list[object], int, datetime]:
        headers = {"Accept": _JSON, "User-Agent": _USER_AGENT}
        try:
            async with self._client.stream("GET", _API_URL, headers=headers) as response:
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError as exc:
                    code = (
                        "REMOTE_OK_RATE_LIMITED"
                        if response.status_code == 429
                        else "REMOTE_OK_HTTP_REJECTED"
                    )
                    status = (
                        OperationalStatus.RATE_LIMITED
                        if response.status_code == 429
                        else (
                            OperationalStatus.UNAVAILABLE
                            if response.status_code >= 500
                            else OperationalStatus.DEGRADED
                        )
                    )
                    raise self._failure(code, status) from exc
                media = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if media != _JSON:
                    raise self._failure(
                        "REMOTE_OK_CONTENT_TYPE_MISMATCH", OperationalStatus.DEGRADED
                    )
                length = response.headers.get("content-length")
                if length is not None and (not length.isdigit() or int(length) > _MAX_BYTES):
                    raise self._failure("REMOTE_OK_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED)
                content = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32768):
                    content.extend(chunk)
                    if len(content) > _MAX_BYTES:
                        raise self._failure(
                            "REMOTE_OK_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED
                        )
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as exc:
            raise self._failure(
                "REMOTE_OK_TRANSPORT_UNAVAILABLE", OperationalStatus.UNAVAILABLE
            ) from exc
        try:
            decoded = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise self._failure("REMOTE_OK_JSON_INVALID", OperationalStatus.DEGRADED) from exc
        if not isinstance(decoded, list):
            raise self._failure("REMOTE_OK_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED)
        return cast(list[object], decoded), len(content), datetime.now(UTC)

    @staticmethod
    def _validate_envelope(payload: list[object]) -> list[object]:
        if not payload or not isinstance(payload[0], dict):
            raise RemoteOkApiConnector._failure(
                "REMOTE_OK_TERMS_NOTICE_MISSING", OperationalStatus.DEGRADED
            )
        legal = _text(cast(dict[str, object], payload[0]).get("legal"), 2000)
        if (
            not legal
            or "link back" not in legal.casefold()
            or "mention remote ok" not in legal.casefold()
        ):
            raise RemoteOkApiConnector._failure(
                "REMOTE_OK_TERMS_NOTICE_INVALID", OperationalStatus.DEGRADED
            )
        return payload[1:]

    def _to_source_item(
        self, raw: object, retrieved: datetime, request: ConnectorDiscoveryRequest
    ) -> SourceItem | None:
        row = _mapping(raw)
        if row is None:
            return None
        job_id = _text(row.get("id"), 80)
        title = _text(row.get("position"), 300)
        url = _url(row.get("url"))
        if not job_id or not job_id.isdigit() or not title or not url:
            return None
        employer = _text(row.get("company"), 240)
        location = _text(row.get("location"), 240)
        tags = _tags(row.get("tags"))
        salary_min, salary_max = _number(row.get("salary_min")), _number(row.get("salary_max"))
        published = _date(row.get("date"))
        metadata: dict[str, object] = {
            "provider": "Remote OK",
            "collection": "remote_jobs",
            "provider_job_id": job_id,
            "employer": employer,
            "location": location,
            "tags": tags,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": None,
            "salary_period": None,
            "publication_date": published.isoformat() if published else None,
            "verified": row.get("verified") if isinstance(row.get("verified"), bool) else None,
            "original": row.get("original") if isinstance(row.get("original"), bool) else None,
            "remote_ok_listing_url": url,
            "required_attribution": _ATTRIBUTION,
            "eligibility_notice": (
                "La localisation est reprise telle que publiée. Elle ne confirme pas à elle seule "
                "l'éligibilité d'un candidat au Bénin."
            ),
            "data_limitations": [
                "La description complète et les logos ne sont pas conservés.",
                (
                    "La devise et la période du salaire ne sont pas fournies par l'API "
                    "et ne sont pas déduites."
                ),
                "L'absence d'une annonce du flux des 100 plus récentes ne prouve pas sa clôture.",
            ],
        }
        snippet = json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        fingerprint = hashlib.sha256(
            json.dumps(
                {"title": title, "url": url, "metadata": metadata},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        missing = {
            key
            for key, value in (
                ("employer", employer),
                ("location", location),
                ("tags", tags),
                ("publication_date", published),
            )
            if value is None or value == []
        }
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
                source_id=self._source_id, external_item_id=job_id, canonical_url=url
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=snippet,
            normalized_text=None,
            author_label="Remote OK",
            content_type=self.content_type,
            published_at=published,
            source_updated_at=None,
            completeness=CompletenessAssessment(
                missing_fields=frozenset(missing),
                limitations=(
                    "remote_ok_structured_metadata_only",
                    "original_remote_ok_link_and_source_attribution_required",
                    "no_logo_or_description_retained",
                    "ai_training_prohibited_by_remote_ok_content_signal",
                ),
            ),
        )

    @staticmethod
    def _failure(code: str, status: OperationalStatus) -> SourceConnectorFailure:
        return SourceConnectorFailure(code=code, operational_status=status)


__all__ = ["RemoteOkApiConnector"]
