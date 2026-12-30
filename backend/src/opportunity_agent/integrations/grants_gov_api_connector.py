"""Governed adapter for the public Grants.gov search and opportunity-detail APIs."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import UTC, date, datetime
from html import unescape
from typing import cast

import httpx

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
    ConnectorDiscoveryResult,
    ConnectorHealthResult,
    ConnectorPagination,
)
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.shared.value_objects.language_code import LanguageCode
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

_SEARCH_URL = "https://api.grants.gov/v1/api/search2"
_DETAIL_URL = "https://api.grants.gov/v1/api/fetchOpportunity"
_PUBLIC_DETAIL_URL = "https://www.grants.gov/search-results-detail/{opportunity_id}"
_JSON_CONTENT_TYPE = "application/json"
_MAX_RESPONSE_BYTES = 5 * 1024 * 1024
_MAX_DISCOVERY_RESULTS = 50
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (public Grants.gov API client)"
GRANTS_GOV_ATTRIBUTION_NOTICE = (
    "This product uses the Grants.gov API but is not endorsed or certified by "
    "the U.S. Department of Health and Human Services."
)


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _string(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized or None


def _descriptions(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    results: list[str] = []
    for entry in cast(list[object], value):
        item = _mapping(entry)
        description = _string(item.get("description")) if item is not None else None
        if description is not None:
            results.append(description)
    return results


def _parse_date(value: object) -> date | None:
    text = _string(value)
    if text is None:
        return None
    for pattern in ("%m/%d/%Y", "%Y-%m-%d-%H-%M-%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    try:
        # Grants.gov sometimes returns a human-readable date with a timezone suffix.
        return datetime.strptime(text[:12], "%b %d, %Y").date()
    except ValueError:
        return None


class GrantsGovApiConnector:
    """Fetch public opportunity listings and details, with bounded JSON responses.

    The connector never accepts URLs from API responses or task messages. It calls
    only the two documented Grants.gov endpoints and stores normalized source items
    with their official public detail URL as provenance. Its default HTTP transport
    pins DNS to globally routable addresses and rejects private/reserved answers.
    """

    connector_id = "grants-gov-api-v1"
    access_method = SourceAccessMethod.OFFICIAL_API
    content_type = _JSON_CONTENT_TYPE
    supports_keyword_discovery = True
    discovery_required_operations = (SourceOperation.FETCH_DETAILS,)
    health_operation = SourceOperation.DISCOVER
    health_purpose = "opportunity_discovery"

    def __init__(
        self,
        *,
        source_id: EntityId,
        max_results_per_discovery: int = 10,
        request_timeout_seconds: float = 12.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_DISCOVERY_RESULTS:
            raise ValueError("Grants.gov result limit must be between 1 and 50.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("Grants.gov timeout must be between 0 and 30 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected Grants.gov HTTP clients must disable redirects.")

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
        """Close only the HTTP client created by this adapter."""
        if self._owns_http_client:
            await self._http_client.aclose()

    async def check_health(self) -> ConnectorHealthResult:
        """Probe the public search endpoint with one result and no detail retrieval."""
        _, byte_count = await self._post_json(
            _SEARCH_URL,
            {
                "rows": 1,
                "oppStatuses": "posted",
                "startRecordNum": 0,
            },
        )
        return ConnectorHealthResult(
            checked_at=datetime.now(UTC),
            content_type=self.content_type,
            bytes_received=byte_count,
        )

    def discovery_cursor_key(self, request: ConnectorDiscoveryRequest) -> str:
        """Fingerprint filters and an optional durable query scope, excluding job IDs."""
        query = {
            "connector": self.connector_id,
            "query_version": 1,
            "opp_statuses": "posted",
            "keyword": request.keyword,
        }
        if request.query_id is not None:
            query["query_id"] = str(request.query_id)
        if request.cursor_scope_id is not None:
            query["cursor_scope_id"] = str(request.cursor_scope_id)
        return hashlib.sha256(
            json.dumps(query, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        """Fetch one bounded page, then retrieve details for its valid opportunity IDs."""
        result_limit = min(request.limit, self._max_results)
        query_fingerprint = self.discovery_cursor_key(request)

        async def search_page(start_record_num: int) -> tuple[dict[str, object], int]:
            body: dict[str, object] = {
                "rows": result_limit,
                "oppStatuses": "posted",
                "startRecordNum": start_record_num,
            }
            if request.keyword is not None:
                body["keyword"] = request.keyword
            data, byte_count = await self._post_json(_SEARCH_URL, body)
            hit_count = self._nonnegative_integer(data.get("hitCount"))
            returned_start = self._nonnegative_integer(data.get("startRecord"))
            raw_page = data.get("oppHits")
            if hit_count is None:
                raise self._invalid_response("GRANTS_GOV_HIT_COUNT_INVALID")
            if returned_start is None or returned_start != start_record_num:
                raise self._invalid_response("GRANTS_GOV_START_RECORD_MISMATCH")
            if not isinstance(raw_page, list):
                raise self._invalid_response("GRANTS_GOV_SEARCH_SHAPE_INVALID")
            if len(raw_page) > result_limit:
                raise self._invalid_response("GRANTS_GOV_PAGE_SIZE_EXCEEDED")
            if raw_page and start_record_num + len(raw_page) > hit_count:
                raise self._invalid_response("GRANTS_GOV_PAGE_EXCEEDS_HIT_COUNT")
            return data, byte_count

        effective_start = request.start_record_num
        previous_page_fingerprint = request.previous_page_fingerprint
        search_data, total_bytes = await search_page(effective_start)
        hit_count = self._nonnegative_integer(search_data.get("hitCount"))
        assert hit_count is not None
        raw_hits = cast(list[object], search_data["oppHits"])

        # The result set may shrink between scheduled pages. Restart from page zero
        # instead of repeatedly returning an empty page at an obsolete offset.
        if not raw_hits and effective_start > 0 and hit_count > 0:
            effective_start = 0
            # A restart begins a new traversal; the last page from the obsolete
            # result set cannot be used to detect repetition at the new first page.
            previous_page_fingerprint = None
            search_data, page_bytes = await search_page(effective_start)
            total_bytes += page_bytes
            hit_count = self._nonnegative_integer(search_data.get("hitCount"))
            assert hit_count is not None
            raw_hits = cast(list[object], search_data["oppHits"])

        # A positive result count with no rows is not a completed empty search.
        # Treat the provider response as temporarily inconsistent so acquisition
        # retries instead of persisting a terminal NO_RESULTS outcome.
        if hit_count > 0 and not raw_hits:
            raise SourceConnectorFailure(
                code="GRANTS_GOV_EMPTY_PAGE_WITH_RESULTS",
                operational_status=OperationalStatus.UNAVAILABLE,
            )

        page_ids: list[int] = []
        for raw_hit in raw_hits:
            hit = _mapping(raw_hit)
            if hit is None:
                continue
            opportunity_id = self._opportunity_id(hit.get("id"))
            if opportunity_id is not None:
                page_ids.append(opportunity_id)

        page_fingerprint = hashlib.sha256(
            json.dumps(page_ids, separators=(",", ":")).encode("ascii")
        ).hexdigest()
        if page_ids and page_fingerprint == previous_page_fingerprint:
            raise SourceConnectorFailure(
                code="GRANTS_GOV_PAGINATION_STALLED",
                operational_status=OperationalStatus.DEGRADED,
            )

        retrieved_at = datetime.now(UTC)
        items: list[SourceItem] = []
        for raw_hit in raw_hits[:result_limit]:
            hit = _mapping(raw_hit)
            if hit is None:
                continue
            opportunity_id = self._opportunity_id(hit.get("id"))
            if opportunity_id is None:
                continue

            detail_data, detail_bytes = await self._post_json(
                _DETAIL_URL,
                {"opportunityId": opportunity_id},
            )
            total_bytes += detail_bytes
            items.append(
                self._to_source_item(
                    hit=hit,
                    detail=detail_data,
                    opportunity_id=opportunity_id,
                    retrieved_at=retrieved_at,
                    request=request,
                )
            )

        page_end = effective_start + len(raw_hits)
        next_start = 0 if not raw_hits or page_end >= hit_count else page_end
        pagination = ConnectorPagination(
            query_fingerprint=query_fingerprint,
            expected_start_record_num=request.start_record_num,
            page_start_record_num=effective_start,
            next_start_record_num=next_start,
            total_results=hit_count,
            page_size=len(raw_hits),
            page_fingerprint=page_fingerprint,
        )
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved_at,
            content_type=self.content_type,
            bytes_received=total_bytes,
            items=tuple(items),
            pagination=pagination,
        )

    @staticmethod
    def _nonnegative_integer(value: object) -> int | None:
        """Parse a non-negative provider count without accepting booleans or floats."""
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            return value if value >= 0 else None
        if isinstance(value, str) and value.isdigit():
            return int(value)
        return None

    async def _post_json(
        self,
        url: str,
        body: Mapping[str, object],
    ) -> tuple[dict[str, object], int]:
        headers = {
            "Accept": _JSON_CONTENT_TYPE,
            "Content-Type": _JSON_CONTENT_TYPE,
            "User-Agent": _USER_AGENT,
        }
        try:
            async with self._http_client.stream(
                "POST", url, json=body, headers=headers
            ) as response:
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError as error:
                    raise self._http_failure(error.response.status_code) from error

                media_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if media_type != _JSON_CONTENT_TYPE:
                    raise self._invalid_response("GRANTS_GOV_CONTENT_TYPE_INVALID")

                length_header = response.headers.get("content-length")
                if length_header is not None:
                    try:
                        declared_length = int(length_header)
                    except ValueError as error:
                        raise self._invalid_response("GRANTS_GOV_CONTENT_LENGTH_INVALID") from error
                    if declared_length < 0 or declared_length > _MAX_RESPONSE_BYTES:
                        raise self._invalid_response("GRANTS_GOV_RESPONSE_TOO_LARGE")

                content = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32 * 1024):
                    content.extend(chunk)
                    if len(content) > _MAX_RESPONSE_BYTES:
                        raise self._invalid_response("GRANTS_GOV_RESPONSE_TOO_LARGE")
        except SourceConnectorFailure:
            raise
        except httpx.HTTPStatusError as error:
            raise self._http_failure(error.response.status_code) from error
        except httpx.RequestError as error:
            raise SourceConnectorFailure(
                code="GRANTS_GOV_TRANSPORT_UNAVAILABLE",
                operational_status=OperationalStatus.UNAVAILABLE,
            ) from error

        if not content:
            raise self._invalid_response("GRANTS_GOV_RESPONSE_EMPTY")
        try:
            decoded = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise self._invalid_response("GRANTS_GOV_JSON_INVALID") from error

        payload = _mapping(decoded)
        if payload is None:
            raise self._invalid_response("GRANTS_GOV_RESPONSE_SHAPE_INVALID")
        error_code = payload.get("errorcode")
        if error_code != 0 and error_code != "0":
            raise self._invalid_response("GRANTS_GOV_API_REPORTED_ERROR")
        data = _mapping(payload.get("data"))
        if data is None:
            raise self._invalid_response("GRANTS_GOV_DATA_MISSING")
        return dict(data), len(content)

    def _to_source_item(
        self,
        *,
        hit: Mapping[str, object],
        detail: Mapping[str, object],
        opportunity_id: int,
        retrieved_at: datetime,
        request: ConnectorDiscoveryRequest,
    ) -> SourceItem:
        synopsis = _mapping(detail.get("synopsis")) or _mapping(detail.get("forecast")) or {}
        title = (
            _string(detail.get("opportunityTitle"))
            or _string(synopsis.get("opportunityTitle"))
            or _string(hit.get("title"))
        )
        title = unescape(title) if title is not None else None
        opportunity_number = _string(detail.get("opportunityNumber")) or _string(hit.get("number"))
        agency_name = _string(synopsis.get("agencyName")) or _string(hit.get("agencyName"))
        agency_code = (
            _string(synopsis.get("agencyCode"))
            or _string(detail.get("owningAgencyCode"))
            or _string(hit.get("agencyCode"))
        )
        applicant_types = _descriptions(synopsis.get("applicantTypes"))
        funding_instruments = _descriptions(synopsis.get("fundingInstruments"))
        funding_categories = _descriptions(synopsis.get("fundingActivityCategories"))
        eligibility_text = _string(synopsis.get("additionalInformationOnEligibility")) or _string(
            synopsis.get("applicantEligibilityDesc")
        )
        synopsis_description = _string(synopsis.get("synopsisDesc"))
        posting_date = _parse_date(synopsis.get("postingDateStr"))
        if posting_date is None:
            posting_date = _parse_date(synopsis.get("postingDate"))
        updated_date = _parse_date(synopsis.get("lastUpdatedDateStr"))
        if updated_date is None:
            updated_date = _parse_date(synopsis.get("lastUpdatedDate"))

        detail_url = _PUBLIC_DETAIL_URL.format(opportunity_id=opportunity_id)
        metadata: dict[str, object] = {
            "opportunity_id": opportunity_id,
            "opportunity_number": opportunity_number,
            "agency_code": agency_code,
            "agency_name": agency_name,
            "open_date": _string(hit.get("openDate")),
            "close_date": _string(hit.get("closeDate")),
            "opportunity_status": _string(hit.get("oppStatus")),
            "document_type": _string(hit.get("docType")),
            "applicant_types": applicant_types,
            "eligibility_text": eligibility_text,
            "funding_instruments": funding_instruments,
            "funding_categories": funding_categories,
            "award_floor": _string(synopsis.get("awardFloorFormatted"))
            or _string(synopsis.get("awardFloor")),
            "award_ceiling": _string(synopsis.get("awardCeilingFormatted"))
            or _string(synopsis.get("awardCeiling")),
            "cost_sharing": synopsis.get("costSharing")
            if isinstance(synopsis.get("costSharing"), bool)
            else None,
            "official_detail_url": detail_url,
            "required_attribution": GRANTS_GOV_ATTRIBUTION_NOTICE,
        }
        snippet = json.dumps(
            metadata,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        fingerprint_payload = {
            **metadata,
            "title": title,
            "synopsis_description": synopsis_description,
            "posting_date": posting_date.isoformat() if posting_date else None,
            "updated_date": updated_date.isoformat() if updated_date else None,
        }
        fingerprint = hashlib.sha256(
            json.dumps(
                fingerprint_payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()

        missing: set[str] = set()
        for field, value in (
            ("title", title),
            ("opportunity_number", opportunity_number),
            ("agency", agency_name or agency_code),
            ("close_date", metadata["close_date"]),
            ("applicant_types", applicant_types or eligibility_text),
        ):
            if value is None or value == []:
                missing.add(field)
        limitations: list[str] = []
        if synopsis_description is None:
            limitations.append("official_synopsis_not_provided_by_api")
        else:
            limitations.append("full_synopsis_not_persisted_metadata_only")
        provenance = SourceProvenance(
            source_id=self._source_id,
            connector_id=self.connector_id,
            original_url=detail_url,
            retrieved_at=retrieved_at,
            query_id=request.query_id,
            job_id=request.job_id,
        )
        return SourceItem.create(
            identity=SourceIdentity(
                source_id=self._source_id,
                external_item_id=str(opportunity_id),
                canonical_url=detail_url,
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=snippet,
            normalized_text=None,
            author_label=agency_name or agency_code,
            content_type=self.content_type,
            language=LanguageCode("en"),
            published_at=posting_date,
            source_updated_at=updated_date,
            completeness=CompletenessAssessment(
                missing_fields=frozenset(missing),
                limitations=tuple(limitations),
            ),
        )

    @staticmethod
    def _opportunity_id(value: object) -> int | None:
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            parsed = value
        elif isinstance(value, str) and value.isdigit():
            parsed = int(value)
        else:
            return None
        return parsed if parsed > 0 else None

    @staticmethod
    def _invalid_response(code: str) -> SourceConnectorFailure:
        return SourceConnectorFailure(
            code=code,
            operational_status=OperationalStatus.DEGRADED,
        )

    @staticmethod
    def _http_failure(status_code: int) -> SourceConnectorFailure:
        if status_code in {401, 403}:
            status = OperationalStatus.AUTH_REQUIRED
            code = "GRANTS_GOV_AUTHORIZATION_REQUIRED"
        elif status_code == 429:
            status = OperationalStatus.RATE_LIMITED
            code = "GRANTS_GOV_RATE_LIMITED"
        elif status_code >= 500:
            status = OperationalStatus.UNAVAILABLE
            code = "GRANTS_GOV_SERVER_UNAVAILABLE"
        else:
            status = OperationalStatus.DEGRADED
            code = "GRANTS_GOV_HTTP_RESPONSE_REJECTED"
        return SourceConnectorFailure(code=code, operational_status=status)


__all__ = ["GRANTS_GOV_ATTRIBUTION_NOTICE", "GrantsGovApiConnector"]
