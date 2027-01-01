"""Governed connector for Jobicy's public remote-jobs JSON API."""

from __future__ import annotations

import hashlib
import html
import json
import math
from collections.abc import Mapping
from datetime import UTC, datetime
from enum import StrEnum
from html.parser import HTMLParser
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

_API_URL = "https://jobicy.com/api/jobs"
_STATUS_URL = "https://jobicy.com/api/jobs/status"
_DOCUMENTATION_URL = "https://jobicy.com/jobs-rss-feed"
_JSON_CONTENT_TYPE = "application/json"
_MAX_RESPONSE_BYTES = 8 * 1024 * 1024
_MAX_PAGE_SIZE = 100
_MAX_CURSOR_LENGTH = 4096
_MAX_EXCERPT_LENGTH = 2400
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (Jobicy public jobs API integration)"
_ATTRIBUTION = "Source : Jobicy. Offre publiée par Jobicy ; consulter la fiche Jobicy originale."


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, *, maximum: int = 500) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = html.unescape(value).strip()
    return normalized[:maximum] or None


def _string_list(value: object, *, maximum_items: int = 20) -> list[str]:
    if not isinstance(value, list):
        return []
    output: list[str] = []
    for item in cast(list[object], value)[:maximum_items]:
        label = _text(item, maximum=160)
        if label is not None and label not in output:
            output.append(label)
    return output


def _positive_integer(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.isdigit():
        parsed = int(value)
        return parsed if parsed > 0 else None
    return None


def _number(value: object) -> int | float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(float(value)) or value < 0:
        return None
    return value


def _parse_datetime(value: object) -> datetime | None:
    raw = _text(value, maximum=80)
    if raw is None:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(UTC)


class _ExcerptParser(HTMLParser):
    """Reduce the provider's short excerpt to bounded plain text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style"}:
            self.hidden_depth += 1
        elif tag.lower() in {"p", "br", "div", "li"} and not self.hidden_depth:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style"} and self.hidden_depth:
            self.hidden_depth -= 1
        elif tag.lower() in {"p", "div", "li"} and not self.hidden_depth:
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self.hidden_depth:
            self.parts.append(data)


def _excerpt(value: object) -> str | None:
    raw = _text(value, maximum=10_000)
    if raw is None:
        return None
    parser = _ExcerptParser()
    parser.feed(raw)
    normalized = " ".join(" ".join(parser.parts).split())
    return normalized[:_MAX_EXCERPT_LENGTH] or None


def _job_url(value: object) -> str | None:
    raw = _text(value, maximum=1000)
    if raw is None:
        return None
    try:
        parts = urlsplit(raw)
        if (
            parts.scheme.lower() != "https"
            or parts.hostname is None
            or parts.hostname.lower() != "jobicy.com"
            or parts.username is not None
            or parts.password is not None
            or parts.fragment
            or not parts.path.startswith("/jobs/")
        ):
            return None
        normalized = canonicalize_http_url(raw)
    except ValueError, InvalidValueObject:
        return None
    return normalized if normalized.startswith("https://jobicy.com/jobs/") else None


class JobicyListingStatus(StrEnum):
    """Provider-confirmed availability state; UNKNOWN is not equivalent to closed."""

    ACTIVE = "active"
    CLOSED = "closed"
    UNKNOWN = "unknown"


class JobicyApiConnector:
    """Fetch one page of Jobicy's seven-day feed and persist its opaque cursor.

    The adapter uses only the public API: no authentication, ATS URL, logo, or full
    HTML description is retained. Each listing keeps its Jobicy URL and attribution.
    Location eligibility is preserved verbatim rather than interpreted as worldwide.
    """

    connector_id = "jobicy-public-jobs-api-v1"
    access_method = SourceAccessMethod.OFFICIAL_API
    content_type = _JSON_CONTENT_TYPE
    supports_keyword_discovery = True
    health_operation = SourceOperation.DISCOVER
    health_purpose = "opportunity_discovery"
    discovery_required_operations: tuple[SourceOperation, ...] = ()

    def __init__(
        self,
        *,
        source_id: EntityId,
        max_results_per_discovery: int = 25,
        request_timeout_seconds: float = 15.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_PAGE_SIZE:
            raise ValueError("Jobicy page size must be between 1 and 100.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("Jobicy timeout must be between 0 and 30 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected Jobicy HTTP clients must disable redirects.")
        self._source_id = source_id
        self._max_results = max_results_per_discovery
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
        if self._owns_http_client:
            await self._http_client.aclose()

    def discovery_cursor_key(self, request: ConnectorDiscoveryRequest) -> str:
        """Fingerprint all filters that Jobicy requires to stay fixed for a cursor."""
        query = {
            "connector": self.connector_id,
            "query_version": 1,
            "count": min(request.limit, self._max_results),
            "tag": request.keyword,
            "query_id": str(request.query_id) if request.query_id is not None else None,
            "cursor_scope_id": (
                str(request.cursor_scope_id) if request.cursor_scope_id is not None else None
            ),
        }
        return hashlib.sha256(
            json.dumps(query, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    async def check_health(self) -> ConnectorHealthResult:
        """Perform a one-record public API probe without persisting a publication."""
        payload, byte_count, checked_at = await self._get_json({"count": 1})
        self._validate_envelope(payload, expected_limit=1)
        return ConnectorHealthResult(
            checked_at=checked_at,
            content_type=self.content_type,
            bytes_received=byte_count,
        )

    async def check_listing_status(
        self, job_ids: tuple[int, ...] | list[int]
    ) -> dict[int, JobicyListingStatus]:
        """Verify up to 100 stored listings without confusing unknown with closed."""
        if not 1 <= len(job_ids) <= 100:
            raise ValueError("Jobicy status checks require between 1 and 100 job IDs.")
        if any(type(job_id) is not int or job_id <= 0 for job_id in job_ids):
            raise ValueError("Jobicy status IDs must be positive integers.")
        if len(set(job_ids)) != len(job_ids):
            raise ValueError("Jobicy status batches must not contain duplicate IDs.")

        payload, _, _ = await self._get_json(
            {"ids": ",".join(str(job_id) for job_id in job_ids)},
            endpoint=_STATUS_URL,
        )
        jobs = payload.get("jobs")
        count = payload.get("count")
        if not isinstance(jobs, list) or type(count) is not int or count != len(jobs):
            raise self._failure("JOBICY_STATUS_RESPONSE_INVALID", OperationalStatus.DEGRADED)
        statuses: dict[int, JobicyListingStatus] = {}
        for entry in cast(list[object], jobs):
            record = _mapping(entry)
            if record is None:
                raise self._failure("JOBICY_STATUS_RECORD_INVALID", OperationalStatus.DEGRADED)
            job_id = _positive_integer(record.get("id"))
            status_text = record.get("status")
            if job_id is None or status_text not in {
                status.value for status in JobicyListingStatus
            }:
                raise self._failure("JOBICY_STATUS_RECORD_INVALID", OperationalStatus.DEGRADED)
            if job_id in statuses or job_id not in job_ids:
                raise self._failure("JOBICY_STATUS_RECORD_INVALID", OperationalStatus.DEGRADED)
            statuses[job_id] = JobicyListingStatus(status_text)
        if set(statuses) != set(job_ids):
            raise self._failure("JOBICY_STATUS_RESPONSE_INCOMPLETE", OperationalStatus.DEGRADED)
        return statuses

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        """Retrieve one feed page; the next page is resumed from the opaque API token."""
        page_size = min(request.limit, self._max_results)
        if request.keyword is not None and not 2 <= len(request.keyword) <= 140:
            raise self._failure("JOBICY_KEYWORD_LENGTH_UNSUPPORTED", OperationalStatus.DEGRADED)
        params: dict[str, str | int] = {"count": page_size}
        if request.keyword is not None:
            params["tag"] = request.keyword
        if request.cursor_token is not None:
            params["cursor"] = request.cursor_token

        try:
            payload, byte_count, retrieved_at = await self._get_json(params)
        except SourceConnectorFailure as error:
            # The provider expires opaque cursors after 24 hours. Restart once for
            # a rejected saved cursor, while keeping the old token in the CAS guard.
            if request.cursor_token is None or error.code != "JOBICY_HTTP_BAD_REQUEST":
                raise
            params.pop("cursor", None)
            payload, byte_count, retrieved_at = await self._get_json(params)

        jobs = self._validate_envelope(payload, expected_limit=page_size)
        raw_next_cursor = payload.get("nextCursor")
        if raw_next_cursor is not None and (
            not isinstance(raw_next_cursor, str)
            or not 1 <= len(raw_next_cursor) <= _MAX_CURSOR_LENGTH
        ):
            raise self._failure("JOBICY_CURSOR_TOKEN_INVALID", OperationalStatus.DEGRADED)
        next_cursor = raw_next_cursor
        has_more = payload.get("hasMore")
        if type(has_more) is not bool:
            raise self._failure("JOBICY_PAGINATION_SHAPE_INVALID", OperationalStatus.DEGRADED)
        if has_more and next_cursor is None:
            raise self._failure("JOBICY_NEXT_CURSOR_MISSING", OperationalStatus.DEGRADED)
        if not has_more and next_cursor is not None:
            raise self._failure("JOBICY_TERMINAL_CURSOR_MISMATCH", OperationalStatus.DEGRADED)
        if has_more and not jobs:
            raise self._failure(
                "JOBICY_EMPTY_PAGE_WITH_MORE_RESULTS", OperationalStatus.UNAVAILABLE
            )

        items: list[SourceItem] = []
        identities: list[str] = []
        for raw_job in jobs:
            data = _mapping(raw_job)
            if data is None:
                continue
            item = self._to_source_item(data, retrieved_at, request)
            if item is None:
                continue
            external_id = item.identity.external_item_id
            if external_id is None or external_id in identities:
                continue
            identities.append(external_id)
            items.append(item)

        page_fingerprint = hashlib.sha256(
            json.dumps(identities, separators=(",", ":")).encode("ascii")
        ).hexdigest()
        if identities and page_fingerprint == request.previous_page_fingerprint:
            raise self._failure("JOBICY_PAGINATION_STALLED", OperationalStatus.DEGRADED)

        pagination = ConnectorPagination(
            query_fingerprint=self.discovery_cursor_key(request),
            expected_start_record_num=0,
            page_start_record_num=0,
            next_start_record_num=0,
            total_results=0,
            page_size=len(items),
            page_fingerprint=page_fingerprint,
            uses_opaque_cursor=True,
            expected_cursor_token=request.cursor_token,
            next_cursor_token=next_cursor,
        )
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved_at,
            content_type=self.content_type,
            bytes_received=byte_count,
            items=tuple(items),
            pagination=pagination,
        )

    async def _get_json(
        self,
        params: Mapping[str, str | int],
        *,
        endpoint: str = _API_URL,
    ) -> tuple[dict[str, object], int, datetime]:
        headers = {"Accept": _JSON_CONTENT_TYPE, "User-Agent": _USER_AGENT}
        try:
            async with self._http_client.stream(
                "GET", endpoint, params=dict(params), headers=headers
            ) as response:
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError as error:
                    raise self._http_failure(error.response.status_code) from error
                media_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if media_type != _JSON_CONTENT_TYPE:
                    raise self._failure("JOBICY_CONTENT_TYPE_MISMATCH", OperationalStatus.DEGRADED)
                declared_length = response.headers.get("content-length")
                if declared_length is not None:
                    try:
                        declared = int(declared_length)
                    except ValueError as error:
                        raise self._failure(
                            "JOBICY_CONTENT_LENGTH_INVALID", OperationalStatus.DEGRADED
                        ) from error
                    if declared < 0 or declared > _MAX_RESPONSE_BYTES:
                        raise self._failure("JOBICY_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED)
                content = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32 * 1024):
                    content.extend(chunk)
                    if len(content) > _MAX_RESPONSE_BYTES:
                        raise self._failure("JOBICY_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED)
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as error:
            raise self._failure(
                "JOBICY_TRANSPORT_UNAVAILABLE", OperationalStatus.UNAVAILABLE
            ) from error
        if not content:
            raise self._failure("JOBICY_RESPONSE_EMPTY", OperationalStatus.DEGRADED)
        try:
            decoded = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise self._failure("JOBICY_JSON_INVALID", OperationalStatus.DEGRADED) from error
        payload = _mapping(decoded)
        if payload is None or payload.get("success") is not True:
            raise self._failure("JOBICY_API_REJECTED_REQUEST", OperationalStatus.DEGRADED)
        return dict(payload), len(content), datetime.now(UTC)

    @staticmethod
    def _validate_envelope(payload: Mapping[str, object], *, expected_limit: int) -> list[object]:
        jobs = payload.get("jobs")
        job_count = payload.get("jobCount")
        if (
            not isinstance(jobs, list)
            or isinstance(job_count, bool)
            or not isinstance(job_count, int)
            or job_count != len(jobs)
            or job_count > expected_limit
        ):
            raise JobicyApiConnector._failure(
                "JOBICY_RESPONSE_SHAPE_INVALID", OperationalStatus.DEGRADED
            )
        return cast(list[object], jobs)

    def _to_source_item(
        self,
        data: Mapping[str, object],
        retrieved_at: datetime,
        request: ConnectorDiscoveryRequest,
    ) -> SourceItem | None:
        job_id = _positive_integer(data.get("id"))
        title = _text(data.get("jobTitle"), maximum=300)
        url = _job_url(data.get("url"))
        if job_id is None or title is None or url is None:
            return None

        employer = _text(data.get("companyName"), maximum=240)
        geography = _text(data.get("jobGeo"), maximum=300)
        excerpt = _excerpt(data.get("jobExcerpt"))
        job_types = _string_list(data.get("jobType"))
        industries = _string_list(data.get("jobIndustry"))
        seniority = _text(data.get("jobLevel"), maximum=120)
        published_at = _parse_datetime(data.get("pubDate"))
        expiry_at = _parse_datetime(data.get("expiryDate"))
        salary_min = _number(data.get("salaryMin"))
        salary_max = _number(data.get("salaryMax"))
        salary_currency = _text(data.get("salaryCurrency"), maximum=12)
        salary_period = _text(data.get("salaryPeriod"), maximum=40)

        metadata: dict[str, object] = {
            "provider": "Jobicy",
            "collection": "remote_jobs",
            "provider_job_id": job_id,
            "employer": employer,
            "geographic_eligibility": geography,
            "employment_types": job_types,
            "industry_categories": industries,
            "seniority": seniority,
            "excerpt": excerpt,
            "publication_date": published_at.isoformat() if published_at else None,
            "scheduled_expiry": expiry_at.isoformat() if expiry_at else None,
            "salary_min": salary_min,
            "salary_max": salary_max,
            "salary_currency": salary_currency,
            "salary_period": salary_period,
            "jobicy_listing_url": url,
            "source_documentation_url": _DOCUMENTATION_URL,
            "required_attribution": _ATTRIBUTION,
            "eligibility_notice": (
                "La zone géographique est reprise telle que publiée par Jobicy. "
                "Elle ne prouve pas à elle seule l'éligibilité d'un candidat au Bénin."
            ),
            "data_limitations": [
                "Le flux public couvre les annonces publiées durant les sept derniers jours.",
                "L'absence du flux après sept jours ne prouve pas que l'offre est clôturée.",
                "La date d'expiration programmée n'est pas assimilée à une date limite ",
                "de candidature.",
                "La description HTML complète et les logos ne sont pas conservés.",
            ],
        }
        snippet = json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        fingerprint = hashlib.sha256(
            json.dumps(
                {"title": title, "url": url, "metadata": metadata},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        missing = {
            name
            for name, value in (
                ("employer", employer),
                ("geographic_eligibility", geography),
                ("employment_types", job_types),
                ("industry_categories", industries),
                ("publication_date", published_at),
            )
            if value is None or value == []
        }
        provenance = SourceProvenance(
            source_id=self._source_id,
            connector_id=self.connector_id,
            original_url=url,
            retrieved_at=retrieved_at,
            query_id=request.query_id,
            job_id=request.job_id,
        )
        return SourceItem.create(
            identity=SourceIdentity(
                source_id=self._source_id,
                external_item_id=str(job_id),
                canonical_url=url,
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=snippet,
            normalized_text=excerpt,
            author_label="Jobicy",
            content_type=self.content_type,
            published_at=published_at,
            source_updated_at=None,
            completeness=CompletenessAssessment(
                missing_fields=frozenset(missing),
                limitations=(
                    "jobicy_public_feed_metadata_only; full_html_description_not_retained",
                    "remote_geographic_eligibility_kept_verbatim; no country_eligibility_inference",
                    "scheduled_expiry_is_not_an_application_deadline",
                    "jobicy_source_attribution_and_original_listing_link_required",
                ),
            ),
        )

    @staticmethod
    def _http_failure(status_code: int) -> SourceConnectorFailure:
        if status_code == 400:
            status, code = OperationalStatus.DEGRADED, "JOBICY_HTTP_BAD_REQUEST"
        elif status_code in {401, 403}:
            status, code = OperationalStatus.AUTH_REQUIRED, "JOBICY_AUTHORIZATION_REQUIRED"
        elif status_code == 429:
            status, code = OperationalStatus.RATE_LIMITED, "JOBICY_RATE_LIMITED"
        elif status_code >= 500:
            status, code = OperationalStatus.UNAVAILABLE, "JOBICY_SERVER_UNAVAILABLE"
        else:
            status, code = OperationalStatus.DEGRADED, "JOBICY_HTTP_RESPONSE_REJECTED"
        return JobicyApiConnector._failure(code, status)

    @staticmethod
    def _failure(code: str, status: OperationalStatus) -> SourceConnectorFailure:
        return SourceConnectorFailure(code=code, operational_status=status)


__all__ = ["JobicyApiConnector"]
