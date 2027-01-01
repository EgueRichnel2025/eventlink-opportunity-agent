"""Governed metadata-only connector for Himalayas' public Remote Jobs API."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from enum import StrEnum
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
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    SourceIdentity,
)
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.common.http.public_network_transport import (
    PublicNetworkAsyncHTTPTransport,
    configured_egress_proxy_url,
)

_SEARCH_URL = "https://himalayas.app/jobs/api/search"
_API_ROOT = "https://himalayas.app/jobs/api"
_JSON = "application/json"
_MAX_RESPONSE_BYTES = 8 * 1024 * 1024
_PROVIDER_PAGE_SIZE = 20
_MAX_CONFIGURED_RESULTS = 20
_MAX_PAGE = 100_000
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (Himalayas public jobs API integration)"
_ATTRIBUTION = "Source : Himalayas. Consultez l'annonce originale sur Himalayas avant de postuler."


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, maximum: int = 500) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized[:maximum] or None


def _text_list(value: object, *, maximum_items: int = 30) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for raw in cast(list[object], value)[:maximum_items]:
        item = _text(raw, 160)
        if item and item not in result:
            result.append(item)
    return result


def _number(value: object) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(float(value)) or value < 0:
        return None
    return value


def _datetime(value: object) -> datetime | None:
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


def _safe_first_party_listing(
    value: object, *, company_slug: str | None = None
) -> tuple[str, str, str] | None:
    """Accept only the documented Himalayas company/job path, never arbitrary URLs."""
    raw = _text(value, 1200)
    if raw is None:
        return None
    try:
        parts = urlsplit(raw)
        port = parts.port
    except ValueError:
        return None
    segments = parts.path.strip("/").split("/")
    if (
        parts.scheme.lower() != "https"
        or parts.hostname is None
        or parts.hostname.lower() != "himalayas.app"
        or parts.username is not None
        or parts.password is not None
        or port not in {None, 443}
        or parts.query
        or parts.fragment
        or len(segments) != 4
        or segments[0] != "companies"
        or segments[2] != "jobs"
        or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,119}", segments[1])
        or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,179}", segments[3])
    ):
        return None
    if company_slug is not None and segments[1] != company_slug:
        return None
    return raw, segments[1], segments[3]


def _unchanged_https_application_link(value: object) -> str | None:
    """Retain the API-provided Apply URL byte-for-byte; never substitute another URL."""
    if not isinstance(value, str) or not value or value != value.strip():
        return None
    if any(ord(character) < 32 for character in value):
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if (
        parts.scheme.lower() != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
    ):
        return None
    return value


class HimalayasListingStatus(StrEnum):
    """Provider-confirmed listing availability; no result means status is not assumed."""

    ACTIVE = "active"
    CLOSED = "closed"


class HimalayasRemoteJobsApiConnector:
    """Discover Benin-eligible remote listings and verify each one is still open.

    Discovery uses Himalayas' official country-filtered JSON API. Each candidate is
    checked through the documented single-job API endpoint before persistence;
    HTTP 404/410 means it is not active. Only structured metadata is retained:
    descriptions, excerpts and company logos are deliberately discarded.
    """

    connector_id = "himalayas-remote-jobs-public-api-v1"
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
        max_results_per_discovery: int = 20,
        request_timeout_seconds: float = 15.0,
        country_code: str = "BJ",
        minimum_request_interval_seconds: float = 2.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_CONFIGURED_RESULTS:
            raise ValueError("Himalayas page size must be between 1 and 20.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("Himalayas timeout must be between 0 and 30 seconds.")
        if not re.fullmatch(r"[A-Z]{2}", country_code):
            raise ValueError("Himalayas country_code must be a two-letter ISO alpha-2 code.")
        if not 0 <= minimum_request_interval_seconds <= 10:
            raise ValueError("Himalayas request interval must be between 0 and 10 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected Himalayas HTTP clients must disable redirects.")
        self._source_id = source_id
        self._max_results = max_results_per_discovery
        self._country_code = country_code
        self._minimum_request_interval_seconds = minimum_request_interval_seconds
        self._request_lock = asyncio.Lock()
        self._last_request_started_at: float | None = None
        self._client = http_client or httpx.AsyncClient(
            transport=PublicNetworkAsyncHTTPTransport(
                proxy_url=configured_egress_proxy_url(),
                max_connections=4,
                max_keepalive_connections=2,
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
            "country": self._country_code,
            "sort": "recent",
            "keyword": request.keyword,
            "limit": min(request.limit, self._max_results),
            "query_id": str(request.query_id) if request.query_id else None,
            "cursor_scope_id": str(request.cursor_scope_id) if request.cursor_scope_id else None,
        }
        return hashlib.sha256(
            json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    async def check_health(self) -> ConnectorHealthResult:
        payload, size, checked = await self._get_json(
            _SEARCH_URL,
            {"country": self._country_code, "sort": "recent", "page": 1},
        )
        self._validate_search_payload(payload)
        return ConnectorHealthResult(
            checked_at=checked,
            content_type=self.content_type,
            bytes_received=size,
        )

    async def check_listing_status(
        self, external_job_ids: tuple[str, ...] | list[str]
    ) -> dict[str, HimalayasListingStatus]:
        """Verify a bounded set of stored listings through the documented detail API."""
        if not 1 <= len(external_job_ids) <= 50:
            raise ValueError("Himalayas status checks require between 1 and 50 listing IDs.")
        if len(set(external_job_ids)) != len(external_job_ids):
            raise ValueError("Himalayas status batches must not contain duplicate listing IDs.")
        statuses: dict[str, HimalayasListingStatus] = {}
        for external_id in external_job_ids:
            if "/" not in external_id:
                raise ValueError("Himalayas listing IDs must contain company/job slugs.")
            company_slug, job_slug = external_id.split("/", maxsplit=1)
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,119}", company_slug) or not re.fullmatch(
                r"[a-z0-9][a-z0-9-]{0,179}", job_slug
            ):
                raise ValueError("Himalayas listing IDs contain invalid slugs.")
            detail = await self._fetch_job_detail(company_slug, job_slug)
            if detail is None:
                statuses[external_id] = HimalayasListingStatus.CLOSED
                continue
            listing = _safe_first_party_listing(detail.get("guid"), company_slug=company_slug)
            if listing is None or listing[2] != job_slug:
                raise self._failure(
                    "HIMALAYAS_STATUS_IDENTITY_MISMATCH", OperationalStatus.DEGRADED
                )
            expiry = _datetime(detail.get("expiryDate"))
            statuses[external_id] = (
                HimalayasListingStatus.CLOSED
                if expiry is not None and expiry <= datetime.now(UTC)
                else HimalayasListingStatus.ACTIVE
            )
        return statuses

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        page, page_offset = self._page_from_cursor(request.cursor_token)
        if request.keyword is not None and not 2 <= len(request.keyword) <= 140:
            raise self._failure("HIMALAYAS_KEYWORD_LENGTH_UNSUPPORTED", OperationalStatus.DEGRADED)
        params: dict[str, str | int] = {
            "country": self._country_code,
            "sort": "recent",
            "page": page,
        }
        if request.keyword is not None:
            params["q"] = request.keyword
        payload, size, retrieved_at = await self._get_json(_SEARCH_URL, params)
        records = self._validate_search_payload(payload)

        items: list[SourceItem] = []
        page_ids: list[str] = []
        maximum = min(request.limit, self._max_results)
        next_offset: int | None = None
        for record_index in range(page_offset, len(records)):
            record = _mapping(records[record_index])
            if record is None:
                raise self._failure("HIMALAYAS_JOB_RECORD_INVALID", OperationalStatus.DEGRADED)
            listing = _safe_first_party_listing(
                record.get("guid"), company_slug=_text(record.get("companySlug"), 120)
            )
            if listing is None:
                continue
            listing_url, company_slug, job_slug = listing
            external_id = f"{company_slug}/{job_slug}"
            page_ids.append(external_id)

            # Exclude already-expired records before the per-listing status call.
            search_expiry = _datetime(record.get("expiryDate"))
            if search_expiry is not None and search_expiry <= retrieved_at:
                continue

            detail = await self._fetch_job_detail(company_slug, job_slug)
            if detail is None:
                continue
            detail_listing = _safe_first_party_listing(
                detail.get("guid"), company_slug=company_slug
            )
            if detail_listing is None or detail_listing[0] != listing_url:
                raise self._failure(
                    "HIMALAYAS_DETAIL_IDENTITY_MISMATCH", OperationalStatus.DEGRADED
                )
            detail_expiry = _datetime(detail.get("expiryDate"))
            if detail_expiry is not None and detail_expiry <= retrieved_at:
                continue
            item = self._to_source_item(
                detail,
                listing_url=listing_url,
                company_slug=company_slug,
                job_slug=job_slug,
                retrieved_at=retrieved_at,
                request=request,
            )
            if item is not None:
                items.append(item)
            # Do not discard the remainder of a fixed-size provider page when the
            # worker asks for fewer items than the page contains.
            if len(items) >= maximum and record_index + 1 < len(records):
                next_offset = record_index + 1
                break

        page_fingerprint = hashlib.sha256(
            json.dumps(
                {"page": page, "offset": page_offset, "ids": page_ids},
                ensure_ascii=True,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("ascii")
        ).hexdigest()
        if page_ids and page_fingerprint == request.previous_page_fingerprint:
            raise self._failure("HIMALAYAS_PAGINATION_STALLED", OperationalStatus.DEGRADED)

        # totalCount is an estimate and short non-empty pages are not terminal.
        if not records:
            next_cursor = None
        elif next_offset is not None:
            next_cursor = f"page:{page}:offset:{next_offset}"
        else:
            next_cursor = f"page:{page + 1}"
        pagination = ConnectorPagination(
            query_fingerprint=self.discovery_cursor_key(request),
            expected_start_record_num=0,
            page_start_record_num=0,
            next_start_record_num=0,
            total_results=0,
            page_size=len(records),
            page_fingerprint=page_fingerprint,
            uses_opaque_cursor=True,
            expected_cursor_token=request.cursor_token,
            next_cursor_token=next_cursor,
        )
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved_at,
            content_type=self.content_type,
            bytes_received=size,
            items=tuple(items),
            pagination=pagination,
        )

    @staticmethod
    def _page_from_cursor(cursor: str | None) -> tuple[int, int]:
        if cursor is None:
            return 1, 0
        match = re.fullmatch(r"page:([1-9][0-9]{0,5})(?::offset:([0-9]{1,2}))?", cursor)
        if match is None:
            raise HimalayasRemoteJobsApiConnector._failure(
                "HIMALAYAS_CURSOR_INVALID", OperationalStatus.DEGRADED
            )
        page = int(match.group(1))
        offset = int(match.group(2) or "0")
        if page > _MAX_PAGE or offset >= _PROVIDER_PAGE_SIZE:
            raise HimalayasRemoteJobsApiConnector._failure(
                "HIMALAYAS_CURSOR_INVALID", OperationalStatus.DEGRADED
            )
        return page, offset

    async def _fetch_job_detail(
        self, company_slug: str, job_slug: str
    ) -> Mapping[str, object] | None:
        endpoint = f"{_API_ROOT}/companies/{company_slug}/jobs/{job_slug}"
        try:
            payload, _size, _retrieved = await self._get_json(endpoint, {}, allow_closed=True)
        except _ClosedListing:
            return None
        job = _mapping(payload.get("job"))
        if job is None:
            raise self._failure("HIMALAYAS_DETAIL_RESPONSE_INVALID", OperationalStatus.DEGRADED)
        return job

    async def _wait_for_request_slot(self) -> None:
        """Serialize requests and stay below conservative no-key API request rates."""
        async with self._request_lock:
            now = time.monotonic()
            if self._last_request_started_at is not None:
                elapsed = now - self._last_request_started_at
                delay = self._minimum_request_interval_seconds - elapsed
                if delay > 0:
                    await asyncio.sleep(delay)
            self._last_request_started_at = time.monotonic()

    async def _get_json(
        self,
        endpoint: str,
        params: Mapping[str, str | int],
        *,
        allow_closed: bool = False,
    ) -> tuple[dict[str, object], int, datetime]:
        headers = {"Accept": _JSON, "User-Agent": _USER_AGENT}
        await self._wait_for_request_slot()
        try:
            async with self._client.stream(
                "GET", endpoint, params=dict(params), headers=headers
            ) as response:
                if allow_closed and response.status_code in {404, 410}:
                    raise _ClosedListing
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError as error:
                    status_code = error.response.status_code
                    if status_code == 429:
                        status, code = OperationalStatus.RATE_LIMITED, "HIMALAYAS_RATE_LIMITED"
                    elif status_code in {401, 403}:
                        status, code = OperationalStatus.AUTH_REQUIRED, "HIMALAYAS_AUTH_REQUIRED"
                    elif status_code >= 500:
                        status, code = OperationalStatus.UNAVAILABLE, "HIMALAYAS_SERVER_UNAVAILABLE"
                    else:
                        status, code = OperationalStatus.DEGRADED, "HIMALAYAS_HTTP_REJECTED"
                    raise self._failure(code, status) from error
                media = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if media != _JSON:
                    raise self._failure(
                        "HIMALAYAS_CONTENT_TYPE_MISMATCH", OperationalStatus.DEGRADED
                    )
                declared = response.headers.get("content-length")
                if declared is not None and (
                    not declared.isdigit() or int(declared) > _MAX_RESPONSE_BYTES
                ):
                    raise self._failure("HIMALAYAS_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED)
                content = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32 * 1024):
                    content.extend(chunk)
                    if len(content) > _MAX_RESPONSE_BYTES:
                        raise self._failure(
                            "HIMALAYAS_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED
                        )
        except _ClosedListing:
            raise
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as error:
            raise self._failure(
                "HIMALAYAS_TRANSPORT_UNAVAILABLE", OperationalStatus.UNAVAILABLE
            ) from error
        if not content:
            raise self._failure("HIMALAYAS_RESPONSE_EMPTY", OperationalStatus.DEGRADED)
        try:
            decoded = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise self._failure("HIMALAYAS_JSON_INVALID", OperationalStatus.DEGRADED) from error
        payload = _mapping(decoded)
        if payload is None:
            raise self._failure("HIMALAYAS_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED)
        return dict(payload), len(content), datetime.now(UTC)

    @staticmethod
    def _validate_search_payload(payload: Mapping[str, object]) -> list[object]:
        jobs = payload.get("jobs")
        if not isinstance(jobs, list):
            raise HimalayasRemoteJobsApiConnector._failure(
                "HIMALAYAS_SEARCH_RESPONSE_INVALID", OperationalStatus.DEGRADED
            )
        records = cast(list[object], jobs)
        if len(records) > _PROVIDER_PAGE_SIZE:
            raise HimalayasRemoteJobsApiConnector._failure(
                "HIMALAYAS_SEARCH_RESPONSE_INVALID", OperationalStatus.DEGRADED
            )
        # totalCount is deliberately not used as a terminal-pagination signal.
        return records

    def _to_source_item(
        self,
        data: Mapping[str, object],
        *,
        listing_url: str,
        company_slug: str,
        job_slug: str,
        retrieved_at: datetime,
        request: ConnectorDiscoveryRequest,
    ) -> SourceItem | None:
        title = _text(data.get("title"), 300)
        if title is None:
            return None
        company = _text(data.get("companyName"), 240)
        employment_type = _text(data.get("employmentType"), 120)
        seniority = _text(data.get("seniority"), 120)
        location_restrictions = _text_list(data.get("locationRestrictions"))
        timezone_restrictions = _text_list(data.get("timezoneRestrictions"))
        categories = _text_list(data.get("categories"))
        parent_categories = _text_list(data.get("parentCategories"))
        salary_min = _number(data.get("minSalary"))
        salary_max = _number(data.get("maxSalary"))
        salary_currency = _text(data.get("currency"), 12)
        salary_period = _text(data.get("salaryPeriod"), 40)
        published_at = _datetime(data.get("pubDate"))
        expiry_at = _datetime(data.get("expiryDate"))
        application_link = _unchanged_https_application_link(data.get("applicationLink"))
        external_id = f"{company_slug}/{job_slug}"

        metadata: dict[str, object] = {
            "provider": "Himalayas",
            "collection": "remote_jobs",
            "provider_job_id": external_id,
            "company_name": company,
            "company_slug": company_slug,
            "employment_type": employment_type,
            "seniority": seniority,
            "location_restrictions": location_restrictions,
            "timezone_restrictions": timezone_restrictions,
            "categories": categories,
            "parent_categories": parent_categories,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "salary_period": salary_period,
            "publication_date": published_at.isoformat() if published_at else None,
            "scheduled_expiry": expiry_at.isoformat() if expiry_at else None,
            "application_link": application_link,
            "himalayas_listing_url": listing_url,
            "status_verified_open": True,
            "status_verified_at": retrieved_at.isoformat(),
            "required_attribution": _ATTRIBUTION,
            "source_api_url": "https://himalayas.app/api",
            "eligibility_notice": (
                "Les restrictions de pays et de fuseau horaire sont reprises telles que "
                "publiées par Himalayas ; elles ne remplacent pas la vérification des "
                "conditions propres à chaque candidature."
            ),
            "data_limitations": [
                (
                    "Seules les données structurées utiles sont conservées ; description, "
                    "extrait et logo exclus."
                ),
                (
                    "La date d'expiration programmée n'est pas assimilée à une date limite "
                    "de candidature."
                ),
                (
                    "L'offre a été vérifiée ouverte via l'API individuelle Himalayas lors "
                    "de cette collecte."
                ),
                (
                    "application_link est conservé exactement comme fourni par l'API ; "
                    "aucun lien alternatif n'est substitué."
                ),
            ],
        }
        snippet = json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        fingerprint = hashlib.sha256(
            json.dumps(
                {"title": title, "url": listing_url, "metadata": metadata},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        missing = {
            name
            for name, value in (
                ("company_name", company),
                ("employment_type", employment_type),
                ("seniority", seniority),
                ("location_restrictions", location_restrictions),
                ("timezone_restrictions", timezone_restrictions),
                ("categories", categories),
                ("publication_date", published_at),
            )
            if value is None or value == []
        }
        provenance = SourceProvenance(
            source_id=self._source_id,
            connector_id=self.connector_id,
            original_url=listing_url,
            retrieved_at=retrieved_at,
            query_id=request.query_id,
            job_id=request.job_id,
        )
        return SourceItem.create(
            identity=SourceIdentity(
                source_id=self._source_id,
                external_item_id=external_id,
                canonical_url=listing_url,
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=snippet,
            normalized_text=None,
            author_label="Himalayas",
            content_type=self.content_type,
            published_at=published_at,
            source_updated_at=None,
            completeness=CompletenessAssessment(
                missing_fields=frozenset(missing),
                limitations=(
                    "himalayas_public_api_structured_metadata_only",
                    "full_description_excerpt_and_company_logo_not_retained",
                    "scheduled_expiry_is_not_an_application_deadline",
                    "listing_status_verified_open_at_retrieval_time",
                    "himalayas_attribution_and_original_listing_link_required",
                    "application_link_must_be_used_unchanged_for_apply_action",
                ),
            ),
        )

    @staticmethod
    def _failure(code: str, status: OperationalStatus) -> SourceConnectorFailure:
        return SourceConnectorFailure(code=code, operational_status=status)


class _ClosedListing(Exception):
    """Internal sentinel for the provider's documented 404/410 closed states."""


__all__ = ["HimalayasListingStatus", "HimalayasRemoteJobsApiConnector"]
