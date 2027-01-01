"""Governed metadata-only connector for an approved edX Course Catalog API catalog."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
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
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.common.http.public_network_transport import (
    PublicNetworkAsyncHTTPTransport,
    configured_egress_proxy_url,
)

_API_BASE = "https://api.edx.org"
_TOKEN_URL = f"{_API_BASE}/oauth2/v1/access_token"
_JSON = "application/json"
_MAX_RESPONSE_BYTES = 4 * 1024 * 1024
_MAX_RESULTS = 100
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (authorized edX Course Catalog API client)"
_ATTRIBUTION = "Source : edX. Consulter la fiche officielle edX pour les informations à jour."


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, maximum: int = 240) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = " ".join(value.split())
    return normalized[:maximum] or None


def _strings(value: object, *, key: str = "name", maximum_items: int = 20) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for entry in cast(list[object], value)[:maximum_items]:
        if isinstance(entry, str):
            label = _text(entry, 120)
        else:
            item = _mapping(entry)
            label = _text(item.get(key), 120) if item is not None else None
        if label and label not in result:
            result.append(label)
    return result


def _parse_datetime(value: object) -> datetime | None:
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


def _official_course_url(value: object) -> str | None:
    raw = _text(value, 1000)
    if raw is None:
        return None
    try:
        parts = urlsplit(raw)
    except ValueError:
        return None
    host = (parts.hostname or "").lower()
    if (
        parts.scheme.lower() != "https"
        or host not in {"edx.org", "www.edx.org"}
        or parts.username is not None
        or parts.password is not None
        or not parts.path.startswith("/")
    ):
        return None
    return raw


def _organizations(value: object) -> list[str]:
    return _strings(value, key="name", maximum_items=10)


def _course_runs(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    runs: list[dict[str, object]] = []
    for raw in cast(list[object], value)[:10]:
        run = _mapping(raw)
        if run is None:
            continue
        seats_value = run.get("seats")
        seats: list[dict[str, object]] = []
        if isinstance(seats_value, list):
            for raw_seat in cast(list[object], seats_value)[:6]:
                seat = _mapping(raw_seat)
                if seat is None:
                    continue
                seat_type = _text(seat.get("type"), 60)
                if seat_type is None:
                    continue
                price = _text(seat.get("price"), 40)
                currency = _text(seat.get("currency"), 8)
                seats.append(
                    {
                        "type": seat_type,
                        "price": price,
                        "currency": currency,
                        "upgrade_deadline": _text(seat.get("upgrade_deadline"), 80),
                    }
                )
        runs.append(
            {
                "key": _text(run.get("key"), 160),
                "start": _text(run.get("start"), 80),
                "end": _text(run.get("end"), 80),
                "enrollment_start": _text(run.get("enrollment_start"), 80),
                "enrollment_end": _text(run.get("enrollment_end"), 80),
                "language": _text(run.get("content_language"), 20),
                "transcript_languages": _strings(run.get("transcript_languages"), maximum_items=20),
                "pacing": _text(run.get("pacing_type"), 40),
                "min_effort_hours_per_week": (
                    run.get("min_effort")
                    if type(run.get("min_effort")) is int and run["min_effort"] >= 0
                    else None
                ),
                "max_effort_hours_per_week": (
                    run.get("max_effort")
                    if type(run.get("max_effort")) is int and run["max_effort"] >= 0
                    else None
                ),
                "seats": seats,
            }
        )
    return runs


def _seat_is_explicitly_free(seat: Mapping[str, object]) -> bool:
    price = _text(seat.get("price"), 40)
    if price is None:
        return False
    try:
        return Decimal(price) == Decimal("0")
    except InvalidOperation:
        return False


def _unambiguous_run_date(runs: list[dict[str, object]], key: str) -> str | None:
    dates = {
        parsed.date().isoformat()
        for run in runs
        if (parsed := _parse_datetime(run.get(key))) is not None
    }
    return next(iter(dates)) if len(dates) == 1 else None


class EdXCourseCatalogApiConnector:
    """Read one edX-created catalog using credentials approved for this API client.

    The adapter calls only the documented OAuth and Course Catalog API endpoints.
    It stores compact structured metadata, not course descriptions, instructor bios,
    images, videos, learner data, or course materials. The configured catalog ID is
    supplied by edX; this is not a general-purpose scraper for edX's public website.
    """

    connector_id = "edx-course-catalog-api-v1"
    access_method = SourceAccessMethod.OFFICIAL_API
    content_type = _JSON
    supports_keyword_discovery = True
    health_operation = SourceOperation.CHECK_HEALTH
    health_purpose = "course_catalog_discovery"
    discovery_required_operations: tuple[SourceOperation, ...] = ()

    def __init__(
        self,
        *,
        source_id: EntityId,
        client_id: str,
        client_secret: str,
        catalog_id: int,
        max_results_per_discovery: int = 50,
        request_timeout_seconds: float = 15.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not client_id.strip() or not client_secret.strip():
            raise ValueError("edX API client credentials must not be blank.")
        if type(catalog_id) is not int or catalog_id <= 0:
            raise ValueError("edX catalog ID must be a positive integer.")
        if not 1 <= max_results_per_discovery <= _MAX_RESULTS:
            raise ValueError("edX result limit must be between 1 and 100.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("edX API timeout must be between 0 and 30 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected edX HTTP clients must disable redirects.")

        self._source_id = source_id
        self._client_id = client_id
        self._client_secret = client_secret
        self._catalog_id = catalog_id
        self._max_results = max_results_per_discovery
        self._client = http_client or httpx.AsyncClient(
            transport=PublicNetworkAsyncHTTPTransport(
                proxy_url=configured_egress_proxy_url(),
                max_connections=3,
                max_keepalive_connections=2,
            ),
            timeout=httpx.Timeout(request_timeout_seconds),
            follow_redirects=False,
            trust_env=False,
        )
        self._owns_client = http_client is None
        self._token_lock = asyncio.Lock()
        self._access_token: str | None = None
        self._token_expires_at: datetime | None = None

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
            "catalog_id": self._catalog_id,
            "keyword": request.keyword,
            "limit": min(request.limit, self._max_results),
            "query_id": str(request.query_id) if request.query_id else None,
            "cursor_scope_id": str(request.cursor_scope_id) if request.cursor_scope_id else None,
        }
        return hashlib.sha256(
            json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    async def check_health(self) -> ConnectorHealthResult:
        payload, size, checked = await self._api_get(f"/catalog/v1/catalogs/{self._catalog_id}/")
        catalog_id = payload.get("id")
        if type(catalog_id) is not int or catalog_id != self._catalog_id:
            raise self._failure("EDX_CATALOG_IDENTITY_MISMATCH", OperationalStatus.DEGRADED)
        return ConnectorHealthResult(
            checked_at=checked, content_type=self.content_type, bytes_received=size
        )

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        page_size = min(request.limit, self._max_results)
        if request.start_record_num % page_size != 0:
            raise ValueError("edX catalog offset must be aligned to the requested page size.")
        fingerprint = self.discovery_cursor_key(request)
        payload, total_bytes, retrieved = await self._api_get(
            f"/catalog/v1/catalogs/{self._catalog_id}/courses/",
            params={"limit": page_size, "offset": request.start_record_num},
        )
        total_results = payload.get("count")
        raw_results = payload.get("results")
        next_page = payload.get("next")
        if type(total_results) is not int or total_results < 0:
            raise self._failure("EDX_CATALOG_COUNT_INVALID", OperationalStatus.DEGRADED)
        if not isinstance(raw_results, list) or len(raw_results) > page_size:
            raise self._failure("EDX_CATALOG_RESULTS_INVALID", OperationalStatus.DEGRADED)
        if next_page is not None and not isinstance(next_page, str):
            raise self._failure("EDX_CATALOG_NEXT_LINK_INVALID", OperationalStatus.DEGRADED)

        raw_items = cast(list[object], raw_results)
        page_end = request.start_record_num + len(raw_items)
        if page_end > total_results:
            raise self._failure("EDX_CATALOG_PAGE_EXCEEDS_COUNT", OperationalStatus.DEGRADED)
        if raw_items and len(raw_items) < page_size and page_end < total_results:
            raise self._failure("EDX_CATALOG_PARTIAL_PAGE", OperationalStatus.DEGRADED)
        if page_end < total_results and not next_page:
            raise self._failure("EDX_CATALOG_NEXT_PAGE_MISSING", OperationalStatus.DEGRADED)

        items: list[SourceItem] = []
        page_keys: list[str] = []
        for raw in raw_items:
            row = _mapping(raw)
            if row is None:
                continue
            item = self._to_source_item(row, retrieved, request)
            if item is None:
                continue
            key = item.identity.external_item_id
            if key is None:
                continue
            page_keys.append(key)
            if request.keyword is not None:
                metadata = json.loads(item.snippet or "{}")
                haystack = " ".join(
                    [
                        item.title or "",
                        " ".join(metadata.get("organizations") or []),
                        " ".join(metadata.get("subjects") or []),
                        str(metadata.get("level") or ""),
                        " ".join(
                            run.get("language") or "" for run in metadata.get("course_runs") or []
                        ),
                    ]
                ).casefold()
                query_tokens = tuple(
                    token for token in request.keyword.casefold().split() if len(token) > 1
                )
                if not query_tokens or not all(token in haystack for token in query_tokens):
                    continue
            items.append(item)

        page_fingerprint = hashlib.sha256(
            json.dumps(page_keys, separators=(",", ":")).encode()
        ).hexdigest()
        if page_keys and page_fingerprint == request.previous_page_fingerprint:
            raise self._failure("EDX_CATALOG_PAGINATION_STALLED", OperationalStatus.DEGRADED)
        next_start = 0 if page_end >= total_results or not raw_items else page_end
        pagination = ConnectorPagination(
            query_fingerprint=fingerprint,
            expected_start_record_num=request.start_record_num,
            page_start_record_num=request.start_record_num,
            next_start_record_num=next_start,
            total_results=total_results,
            page_size=len(raw_items),
            page_fingerprint=page_fingerprint,
        )
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved,
            content_type=self.content_type,
            bytes_received=total_bytes,
            items=tuple(items),
            pagination=pagination,
        )

    async def _api_get(
        self, path: str, *, params: Mapping[str, int] | None = None
    ) -> tuple[dict[str, object], int, datetime]:
        if not path.startswith("/catalog/v1/"):
            raise ValueError("edX API path is not allow-listed.")
        token = await self._get_access_token()
        payload, size, status = await self._request_json(
            f"{_API_BASE}{path}",
            headers={"Authorization": f"JWT {token}", "Accept": _JSON},
            params=params,
        )
        if status == 401:
            async with self._token_lock:
                self._access_token = None
                self._token_expires_at = None
            token = await self._get_access_token()
            payload, size, status = await self._request_json(
                f"{_API_BASE}{path}",
                headers={"Authorization": f"JWT {token}", "Accept": _JSON},
                params=params,
            )
        if status >= 400:
            operational = (
                OperationalStatus.RATE_LIMITED
                if status == 429
                else OperationalStatus.AUTH_REQUIRED
                if status in {401, 403}
                else OperationalStatus.UNAVAILABLE
                if status >= 500
                else OperationalStatus.DEGRADED
            )
            raise self._failure(
                "EDX_API_RATE_LIMITED" if status == 429 else "EDX_API_REQUEST_REJECTED",
                operational,
            )
        data = _mapping(payload)
        if data is None:
            raise self._failure("EDX_API_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED)
        return dict(data), size, datetime.now(UTC)

    async def _get_access_token(self) -> str:
        now = datetime.now(UTC)
        if (
            self._access_token
            and self._token_expires_at is not None
            and now < self._token_expires_at
        ):
            return self._access_token
        async with self._token_lock:
            now = datetime.now(UTC)
            if (
                self._access_token
                and self._token_expires_at is not None
                and now < self._token_expires_at
            ):
                return self._access_token
            payload, _, status = await self._request_json(
                _TOKEN_URL,
                method="POST",
                data={
                    "grant_type": "client_credentials",
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "token_type": "jwt",
                },
                headers={
                    "Accept": _JSON,
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
            if status >= 400:
                raise self._failure(
                    "EDX_API_CREDENTIALS_REJECTED",
                    OperationalStatus.AUTH_REQUIRED
                    if status in {400, 401, 403}
                    else OperationalStatus.UNAVAILABLE,
                )
            data = _mapping(payload)
            access_token = _text(data.get("access_token"), 8192) if data else None
            expires_in = data.get("expires_in") if data else None
            if not access_token:
                raise self._failure(
                    "EDX_API_TOKEN_RESPONSE_INVALID", OperationalStatus.AUTH_REQUIRED
                )
            lifetime = expires_in if type(expires_in) is int and 60 <= expires_in <= 86_400 else 300
            self._access_token = access_token
            self._token_expires_at = now + timedelta(seconds=max(30, lifetime - 30))
            return access_token

    async def _request_json(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: Mapping[str, str],
        params: Mapping[str, int] | None = None,
        data: Mapping[str, str] | None = None,
    ) -> tuple[object, int, int]:
        content = bytearray()
        try:
            async with self._client.stream(
                method,
                url,
                params=params,
                data=data,
                headers={"User-Agent": _USER_AGENT, **headers},
            ) as response:
                if response.status_code >= 400:
                    return {}, 0, response.status_code
                media_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if media_type != _JSON:
                    raise self._failure("EDX_API_CONTENT_TYPE_INVALID", OperationalStatus.DEGRADED)
                length = response.headers.get("content-length")
                if length is not None and (
                    not length.isdigit() or int(length) > _MAX_RESPONSE_BYTES
                ):
                    raise self._failure("EDX_API_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED)
                async for chunk in response.aiter_bytes(chunk_size=32 * 1024):
                    content.extend(chunk)
                    if len(content) > _MAX_RESPONSE_BYTES:
                        raise self._failure(
                            "EDX_API_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED
                        )
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as error:
            raise self._failure(
                "EDX_API_TRANSPORT_UNAVAILABLE", OperationalStatus.UNAVAILABLE
            ) from error
        if not content:
            raise self._failure("EDX_API_RESPONSE_EMPTY", OperationalStatus.DEGRADED)
        try:
            return json.loads(content), len(content), 200
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise self._failure("EDX_API_JSON_INVALID", OperationalStatus.DEGRADED) from error

    def _to_source_item(
        self,
        row: Mapping[str, object],
        retrieved: datetime,
        request: ConnectorDiscoveryRequest,
    ) -> SourceItem | None:
        course_key = _text(row.get("key"), 200)
        title = _text(row.get("title"), 300)
        course_url = _official_course_url(row.get("marketing_url"))
        if not course_key or not title or not course_url:
            return None
        organizations = _organizations(row.get("owners"))
        sponsors = _organizations(row.get("sponsors"))
        subjects = _strings(row.get("subjects"), maximum_items=20)
        level = _text(row.get("level_type"), 60)
        runs = _course_runs(row.get("course_runs"))
        has_audit_track = any(
            seat.get("type", "").casefold() == "audit"
            for run in runs
            for seat in run.get("seats", [])
        )
        has_free_audit = any(
            seat.get("type", "").casefold() == "audit" and _seat_is_explicitly_free(seat)
            for run in runs
            for seat in run.get("seats", [])
        )
        has_paid_or_verified_track = any(
            seat.get("type", "").casefold() in {"verified", "professional education", "credit"}
            for run in runs
            for seat in run.get("seats", [])
        )
        modified = _parse_datetime(row.get("modified"))
        metadata: dict[str, object] = {
            "provider": "edX",
            "collection": "learning_courses",
            "course_key": course_key,
            "organizations": organizations,
            "sponsors": sponsors,
            "subjects": subjects,
            "level": level,
            "course_runs": runs,
            "course_languages": sorted(
                {
                    language
                    for run in runs
                    if (language := _text(run.get("language"), 20)) is not None
                }
            ),
            "program_start_date": _unambiguous_run_date(runs, "start"),
            "program_end_date": _unambiguous_run_date(runs, "end"),
            "course_enrollment_start": _unambiguous_run_date(runs, "enrollment_start"),
            "course_enrollment_end": _unambiguous_run_date(runs, "enrollment_end"),
            "has_audit_track": has_audit_track,
            "has_free_audit_track": has_free_audit,
            "has_paid_or_verified_track": has_paid_or_verified_track,
            "official_course_url": course_url,
            "required_attribution": _ATTRIBUTION,
            "data_limitations": [
                "Les descriptions, supports, images, vidéos et biographies ne sont pas conservés.",
                "La disponibilité et les modalités de paiement peuvent varier selon le pays.",
                "L'éligibilité d'un apprenant au Bénin doit être vérifiée sur la fiche edX.",
                "Les dates ne sont affichées que lorsqu'elles sont publiées par edX.",
            ],
        }
        snippet = json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        fingerprint = hashlib.sha256(
            json.dumps(
                {"course_key": course_key, "title": title, "metadata": metadata},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        missing = {
            key
            for key, value in (
                ("organizations", organizations),
                ("subjects", subjects),
                ("level", level),
                ("course_runs", runs),
                ("modified", modified),
            )
            if value is None or value == []
        }
        provenance = SourceProvenance(
            source_id=self._source_id,
            connector_id=self.connector_id,
            original_url=course_url,
            retrieved_at=retrieved,
            query_id=request.query_id,
            job_id=request.job_id,
        )
        return SourceItem.create(
            identity=SourceIdentity(
                source_id=self._source_id,
                external_item_id=course_key,
                canonical_url=course_url,
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=snippet,
            normalized_text=None,
            author_label=", ".join(organizations) or "edX",
            content_type=self.content_type,
            published_at=modified,
            source_updated_at=modified,
            completeness=CompletenessAssessment(
                missing_fields=frozenset(missing),
                limitations=(
                    "edx_approved_course_catalog_api_metadata_only",
                    "no_course_descriptions_or_learning_materials_retained",
                    "original_edx_course_link_and_attribution_required",
                    "country_specific_access_not_inferred",
                ),
            ),
        )

    @staticmethod
    def _failure(code: str, status: OperationalStatus) -> SourceConnectorFailure:
        return SourceConnectorFailure(code=code, operational_status=status)


__all__ = ["EdXCourseCatalogApiConnector"]
