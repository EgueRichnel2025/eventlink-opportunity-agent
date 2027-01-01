"""Governed metadata-only connector for The Stack's free public Jobs API."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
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

_API_URL = "https://cvybaiwpmbqykurtdned.supabase.co/rest/v1/jobs_public"
_API_KEY = "sb_publishable_a61VjughNnWERjT0fMbHZw_JjWvY0ut"
_JSON = "application/json"
_MAX_BYTES = 5 * 1024 * 1024
_MAX_PAGE_SIZE = 100
_FIELDS = (
    "title,organization,country,location,job_url,slug,remote,visa_sponsorship,"
    "date_posted,employment_type"
)
_ATTRIBUTION = "Jobs from The Stack — https://jobs.trythestack.co"
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (The Stack public jobs API client)"


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, maximum: int = 500) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized[:maximum] or None


def _booleanish(value: object) -> bool | None:
    if type(value) is bool:
        return value
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"true", "yes", "1"}:
            return True
        if normalized in {"false", "no", "0"}:
            return False
    return None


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


def _trusted_listing_url(slug: str) -> str | None:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,180}", slug):
        return None
    return f"https://jobs.trythestack.co/jobs/{slug}"


def _external_https_url(value: object) -> str | None:
    raw = _text(value, 1200)
    if raw is None:
        return None
    try:
        normalized = canonicalize_http_url(raw)
        parts = urlsplit(normalized)
    except InvalidValueObject, ValueError:
        return None
    return normalized if parts.scheme == "https" and parts.hostname else None


class TheStackJobsApiConnector:
    """Read active job metadata, preserving The Stack attribution and both links.

    The Stack permits free commercial use of this API when each displayed job
    carries a followed link to The Stack and its own listing page. Employer job
    URLs are links only; descriptions and employer pages are never fetched.
    """

    connector_id = "the-stack-public-jobs-api-v1"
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
            raise ValueError("The Stack result limit must be between 1 and 100.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("The Stack timeout must be between 0 and 30 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected The Stack HTTP clients must disable redirects.")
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
        rows, size, checked, _ = await self._fetch(offset=0, limit=1)
        if not isinstance(rows, list):
            raise self._failure("THE_STACK_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED)
        return ConnectorHealthResult(checked_at=checked, content_type=_JSON, bytes_received=size)

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        limit = min(request.limit, self._max_results, _MAX_PAGE_SIZE)
        rows, size, retrieved, total = await self._fetch(
            offset=request.start_record_num, limit=limit
        )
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
                        str(metadata.get("employer") or ""),
                        str(metadata.get("country") or ""),
                        str(metadata.get("location") or ""),
                    ]
                ).casefold()
                if request.keyword.casefold() not in haystack:
                    continue
            seen.add(external_id)
            ids.append(external_id)
            items.append(item)
        next_offset = request.start_record_num + len(rows)
        next_start = next_offset if next_offset < total and rows else 0
        page_fingerprint = hashlib.sha256(
            json.dumps(ids, separators=(",", ":")).encode()
        ).hexdigest()
        pagination = ConnectorPagination(
            query_fingerprint=self.discovery_cursor_key(request),
            expected_start_record_num=request.start_record_num,
            page_start_record_num=request.start_record_num,
            next_start_record_num=next_start,
            total_results=total,
            page_size=len(rows),
            page_fingerprint=page_fingerprint,
        )
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved,
            content_type=_JSON,
            bytes_received=size,
            items=tuple(items),
            pagination=pagination,
        )

    async def _fetch(self, *, offset: int, limit: int) -> tuple[list[object], int, datetime, int]:
        params = {
            "select": _FIELDS,
            "order": "date_posted.desc",
            "limit": str(limit),
            "offset": str(offset),
        }
        headers = {
            "apikey": _API_KEY,
            "Accept": _JSON,
            "Prefer": "count=exact",
            "Range-Unit": "items",
            "Range": f"{offset}-{offset + limit - 1}",
            "User-Agent": _USER_AGENT,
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
                    raise self._failure("THE_STACK_HTTP_REJECTED", status) from exc
                media = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if media != _JSON:
                    raise self._failure(
                        "THE_STACK_CONTENT_TYPE_MISMATCH", OperationalStatus.DEGRADED
                    )
                content_range = response.headers.get("content-range", "")
                match = re.fullmatch(r"\d+-\d+/(\d+|\*)", content_range)
                if match is None or match.group(1) == "*":
                    raise self._failure(
                        "THE_STACK_CONTENT_RANGE_INVALID", OperationalStatus.DEGRADED
                    )
                total = int(match.group(1))
                length = response.headers.get("content-length")
                if length is not None and (not length.isdigit() or int(length) > _MAX_BYTES):
                    raise self._failure("THE_STACK_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED)
                body = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32768):
                    body.extend(chunk)
                    if len(body) > _MAX_BYTES:
                        raise self._failure(
                            "THE_STACK_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED
                        )
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as exc:
            raise self._failure(
                "THE_STACK_TRANSPORT_UNAVAILABLE", OperationalStatus.UNAVAILABLE
            ) from exc
        try:
            decoded = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise self._failure("THE_STACK_JSON_INVALID", OperationalStatus.DEGRADED) from exc
        if not isinstance(decoded, list) or len(decoded) > limit:
            raise self._failure("THE_STACK_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED)
        return cast(list[object], decoded), len(body), datetime.now(UTC), total

    def _to_source_item(
        self, row: Mapping[str, object], retrieved: datetime, request: ConnectorDiscoveryRequest
    ) -> SourceItem | None:
        slug = _text(row.get("slug"), 180)
        title = _text(row.get("title"), 300)
        employer = _text(row.get("organization"), 240)
        listing_url = _trusted_listing_url(slug) if slug else None
        apply_url = _external_https_url(row.get("job_url"))
        if not slug or not title or not employer or not listing_url or not apply_url:
            return None
        country = _text(row.get("country"), 120)
        location = _text(row.get("location"), 240)
        remote = _text(row.get("remote"), 80)
        visa = _booleanish(row.get("visa_sponsorship"))
        posted = _date(row.get("date_posted"))
        employment_type = _text(row.get("employment_type"), 80)
        metadata: dict[str, object] = {
            "provider": "The Stack",
            "collection": "remote_jobs",
            "source_record_type": "job_listing",
            "employer": employer,
            "country": country,
            "location": location,
            "remote": remote,
            "visa_sponsorship": visa,
            "publication_date": posted.isoformat() if posted else None,
            "employment_type": employment_type,
            "the_stack_listing_url": listing_url,
            "employer_application_url": apply_url,
            "required_attribution": _ATTRIBUTION,
            "eligibility_notice": (
                "The Stack se concentre sur les postes tech sponsorisés en Europe et les rôles "
                "remote ouverts aux personnes en Europe ; vérifier chaque restriction publiée."
            ),
            "data_limitations": [
                "Métadonnées structurées uniquement ; aucune description ni page employeur copiée.",
                (
                    "Le pays et le mode remote ne garantissent pas l'éligibilité "
                    "d'un candidat béninois."
                ),
                (
                    "Le lien d'affichage The Stack et le lien de candidature "
                    "employeur doivent être conservés."
                ),
            ],
        }
        snippet = json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        fingerprint = hashlib.sha256(snippet.encode()).hexdigest()
        missing = frozenset(
            key
            for key, value in (
                ("country", country),
                ("location", location),
                ("remote", remote),
                ("visa_sponsorship", visa),
                ("publication_date", posted),
                ("employment_type", employment_type),
            )
            if value is None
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
                source_id=self._source_id, external_item_id=slug, canonical_url=listing_url
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=snippet,
            normalized_text=None,
            author_label="The Stack",
            content_type=_JSON,
            published_at=posted,
            source_updated_at=None,
            completeness=CompletenessAssessment(
                missing_fields=missing,
                limitations=(
                    "the_stack_structured_metadata_only",
                    "commercial_use_attribution_and_listing_link_required",
                    "no_description_or_media_retained",
                ),
            ),
        )

    @staticmethod
    def _failure(code: str, status: OperationalStatus) -> SourceConnectorFailure:
        return SourceConnectorFailure(code=code, operational_status=status)


__all__ = ["TheStackJobsApiConnector"]
