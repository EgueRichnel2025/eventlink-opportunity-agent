"""Governed adapter for the European Commission Funding & Tenders public Search API."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from html import unescape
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

_SEARCH_URL = "https://api.tech.ec.europa.eu/search-api/prod/rest/search"
_JSON_CONTENT_TYPE = "application/json"
_MAX_RESPONSE_BYTES = 5 * 1024 * 1024
_MAX_PAGE_SIZE = 100
_ALLOWED_TYPES = ("1", "8")  # Direct grant topics and cascade-funding calls.
_ALLOWED_STATUSES = ("31094501", "31094502")  # Forthcoming/open; omit closed calls.
_DISPLAY_FIELDS = (
    "identifier",
    "reference",
    "title",
    "status",
    "caName",
    "callIdentifier",
    "callTitle",
    "startDate",
    "deadlineDate",
    "deadlineModel",
    "frameworkProgramme",
    "typesOfAction",
    "keywords",
    "language",
    "type",
    "url",
)
_ATTRIBUTION = (
    "Source: European Commission Funding & Tenders Portal. © European Union. "
    "Reuse is subject to the Commission reuse policy (CC BY 4.0 where the content is EU-owned); "
    "indicate changes and check third-party rights."
)
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (European Commission Funding & Tenders public API)"
_FRENCH_QUERY_MARKERS = re.compile(
    r"\b(?:aide|appel|appels|bourse|bourses|candidature|candidatures|"
    r"concours|financement|financements|formation|formations|international|"
    r"opportunite|opportunites|opportunité|opportunités|pour|programme|"
    r"programmes|projet|projets|recherche|stage|stages|subvention|"
    r"subventions|etudiant|etudiants|étudiant|étudiants|universite|"
    r"universites|université|universités|apprentissage|artificielle|"
    r"chercheur|chercheurs|enseignant|enseignants|candidat|candidats)\b|"
    r"[àâçéèêëîïôùûüÿœæ]",
    re.IGNORECASE,
)


def _query_language(keyword: str | None) -> str:
    """Choose one indexed language to avoid duplicate translated topic records."""
    if keyword and _FRENCH_QUERY_MARKERS.search(keyword):
        return "fr"
    return "en"


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, *, maximum: int = 2000) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = unescape(value).strip()
    return normalized[:maximum] or None


def _values(value: object, *, maximum_items: int = 20) -> list[str]:
    if isinstance(value, str):
        candidates: list[object] = [value]
    elif isinstance(value, list):
        candidates = cast(list[object], value)[:maximum_items]
    else:
        return []
    normalized = [_text(item, maximum=1000) for item in candidates]
    return [item for item in normalized if item is not None]


def _first(metadata: Mapping[str, object], key: str, *, maximum: int = 2000) -> str | None:
    values = _values(metadata.get(key), maximum_items=1)
    return _text(values[0], maximum=maximum) if values else None


def _canonical_topic_url(value: object) -> str | None:
    """Accept only canonical topic URLs owned by the official EU portal."""
    text = _text(value, maximum=2048)
    if text is None:
        return None
    try:
        parts = urlsplit(text)
        port = parts.port
    except ValueError:
        return None
    if (
        parts.scheme.lower() != "https"
        or parts.hostname is None
        or parts.hostname.lower() != "ec.europa.eu"
        or port not in {None, 443}
        or parts.username is not None
        or parts.password is not None
        or not parts.path.startswith(
            "/info/funding-tenders/opportunities/portal/screen/opportunities/topic-details/"
        )
    ):
        return None
    identifier_in_path = parts.path.rsplit("/", 1)[-1]
    if not identifier_in_path or len(identifier_in_path) > 160:
        return None
    return text


def _nonnegative_integer(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value >= 0:
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


class EUFundingTendersApiConnector:
    """Fetch bounded call-for-proposal listings from the official EU public API.

    The adapter asks the API for a strict field allowlist; long topic-description
    fragments are not requested or persisted. Applicant eligibility and funding
    facts remain unknown unless a later, separately governed official-page review
    establishes them.
    """

    connector_id = "eu-funding-tenders-api-v1"
    access_method = SourceAccessMethod.OFFICIAL_API
    content_type = _JSON_CONTENT_TYPE
    supports_keyword_discovery = True
    discovery_required_operations: tuple[SourceOperation, ...] = ()
    health_operation = SourceOperation.DISCOVER
    health_purpose = "opportunity_discovery"

    def __init__(
        self,
        *,
        source_id: EntityId,
        max_results_per_discovery: int = 25,
        request_timeout_seconds: float = 15.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_PAGE_SIZE:
            raise ValueError("EU Funding & Tenders page size must be between 1 and 100.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("EU Funding & Tenders timeout must be between 0 and 30 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected EU Funding & Tenders HTTP clients must disable redirects.")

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
        query = {
            "connector": self.connector_id,
            "query_version": 1,
            "types": _ALLOWED_TYPES,
            "statuses": _ALLOWED_STATUSES,
            "language": _query_language(request.keyword),
            "sort": {"field": "startDate", "order": "DESC"},
            "display_fields": _DISPLAY_FIELDS,
            "page_size": min(request.limit, self._max_results),
            "keyword": request.keyword,
            "query_id": str(request.query_id) if request.query_id is not None else None,
            "cursor_scope_id": (
                str(request.cursor_scope_id) if request.cursor_scope_id is not None else None
            ),
        }
        return hashlib.sha256(
            json.dumps(query, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    async def check_health(self) -> ConnectorHealthResult:
        payload, byte_count = await self._search_page(keyword=None, page_number=1, page_size=1)
        if _nonnegative_integer(payload.get("totalResults")) is None:
            raise self._invalid_response("EU_FT_TOTAL_RESULTS_INVALID")
        return ConnectorHealthResult(
            checked_at=datetime.now(UTC),
            content_type=self.content_type,
            bytes_received=byte_count,
        )

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        page_size = min(request.limit, self._max_results)
        if request.start_record_num % page_size != 0:
            raise ValueError(
                "EU Funding & Tenders cursor must be aligned to the configured page size."
            )
        page_number = request.start_record_num // page_size + 1
        payload, byte_count = await self._search_page(
            keyword=request.keyword,
            page_number=page_number,
            page_size=page_size,
        )
        total_results = _nonnegative_integer(payload.get("totalResults"))
        returned_page = _nonnegative_integer(payload.get("pageNumber"))
        raw_results = payload.get("results")
        if total_results is None:
            raise self._invalid_response("EU_FT_TOTAL_RESULTS_INVALID")
        if returned_page != page_number:
            raise self._invalid_response("EU_FT_PAGE_NUMBER_MISMATCH")
        if not isinstance(raw_results, list) or len(raw_results) > page_size:
            raise self._invalid_response("EU_FT_SEARCH_RESULTS_INVALID")
        if request.start_record_num < total_results and not raw_results:
            raise SourceConnectorFailure(
                code="EU_FT_EMPTY_PAGE_BEFORE_TOTAL",
                operational_status=OperationalStatus.DEGRADED,
            )
        if request.start_record_num + len(raw_results) > total_results:
            raise self._invalid_response("EU_FT_PAGE_EXCEEDS_TOTAL_RESULTS")

        retrieved_at = datetime.now(UTC)
        items: list[SourceItem] = []
        identity_values: list[str] = []
        for raw_result in cast(list[object], raw_results):
            result = _mapping(raw_result)
            if result is None:
                continue
            item = self._to_source_item(result=result, retrieved_at=retrieved_at, request=request)
            if item is None:
                continue
            identity_values.append(
                item.identity.external_item_id or str(item.identity.canonical_url)
            )
            items.append(item)

        page_fingerprint = hashlib.sha256(
            json.dumps(identity_values, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        ).hexdigest()
        if identity_values and page_fingerprint == request.previous_page_fingerprint:
            raise SourceConnectorFailure(
                code="EU_FT_PAGINATION_STALLED",
                operational_status=OperationalStatus.DEGRADED,
            )

        page_end = request.start_record_num + len(raw_results)
        next_start = 0 if not raw_results or page_end >= total_results else page_end
        pagination = ConnectorPagination(
            query_fingerprint=self.discovery_cursor_key(request),
            expected_start_record_num=request.start_record_num,
            page_start_record_num=request.start_record_num,
            next_start_record_num=next_start,
            total_results=total_results,
            page_size=len(raw_results),
            page_fingerprint=page_fingerprint,
        )
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved_at,
            content_type=self.content_type,
            bytes_received=byte_count,
            items=tuple(items),
            pagination=pagination,
        )

    async def _search_page(
        self,
        *,
        keyword: str | None,
        page_number: int,
        page_size: int,
    ) -> tuple[dict[str, object], int]:
        query = {
            "bool": {
                "must": [
                    {"term": {"DATASOURCE": "SEDIA"}},
                    {"terms": {"type": list(_ALLOWED_TYPES)}},
                    {"terms": {"status": list(_ALLOWED_STATUSES)}},
                ]
            }
        }
        language = _query_language(keyword)
        parts = {
            "query": ("blob", json.dumps(query, separators=(",", ":")), _JSON_CONTENT_TYPE),
            "languages": ("blob", json.dumps([language]), _JSON_CONTENT_TYPE),
            "sort": (
                "blob",
                json.dumps({"field": "startDate", "order": "DESC"}, separators=(",", ":")),
                _JSON_CONTENT_TYPE,
            ),
            "displayFields": (
                "blob",
                json.dumps(list(_DISPLAY_FIELDS), separators=(",", ":")),
                _JSON_CONTENT_TYPE,
            ),
        }
        params = {
            "apiKey": "SEDIA",
            "text": keyword.strip() if keyword else "*",
            "pageSize": str(page_size),
            "pageNumber": str(page_number),
        }
        try:
            async with self._http_client.stream(
                "POST",
                _SEARCH_URL,
                params=params,
                files=parts,
                headers={
                    "Accept": _JSON_CONTENT_TYPE,
                    "User-Agent": _USER_AGENT,
                    "Referer": "https://ec.europa.eu/info/funding-tenders/opportunities/portal/",
                },
            ) as response:
                if response.status_code == 429:
                    raise SourceConnectorFailure(
                        code="EU_FT_RATE_LIMITED",
                        operational_status=OperationalStatus.RATE_LIMITED,
                    )
                if response.status_code in {401, 403}:
                    raise SourceConnectorFailure(
                        code="EU_FT_ACCESS_DENIED",
                        operational_status=OperationalStatus.AUTH_REQUIRED,
                    )
                if response.status_code >= 500:
                    raise SourceConnectorFailure(
                        code="EU_FT_UPSTREAM_UNAVAILABLE",
                        operational_status=OperationalStatus.UNAVAILABLE,
                    )
                if 300 <= response.status_code < 400:
                    raise SourceConnectorFailure(
                        code="EU_FT_REDIRECT_REJECTED",
                        operational_status=OperationalStatus.DEGRADED,
                    )
                if response.status_code >= 400:
                    raise SourceConnectorFailure(
                        code="EU_FT_REQUEST_REJECTED",
                        operational_status=OperationalStatus.DEGRADED,
                    )
                media_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if media_type != _JSON_CONTENT_TYPE:
                    raise self._invalid_response("EU_FT_CONTENT_TYPE_INVALID")
                length_header = response.headers.get("content-length")
                if length_header is not None:
                    try:
                        declared_length = int(length_header)
                    except ValueError as error:
                        raise self._invalid_response("EU_FT_CONTENT_LENGTH_INVALID") from error
                    if declared_length < 0 or declared_length > _MAX_RESPONSE_BYTES:
                        raise self._invalid_response("EU_FT_RESPONSE_TOO_LARGE")
                content = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32 * 1024):
                    content.extend(chunk)
                    if len(content) > _MAX_RESPONSE_BYTES:
                        raise self._invalid_response("EU_FT_RESPONSE_TOO_LARGE")
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as error:
            raise SourceConnectorFailure(
                code="EU_FT_TRANSPORT_UNAVAILABLE",
                operational_status=OperationalStatus.UNAVAILABLE,
            ) from error

        if not content:
            raise self._invalid_response("EU_FT_RESPONSE_EMPTY")
        try:
            decoded = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise self._invalid_response("EU_FT_JSON_INVALID") from error
        payload = _mapping(decoded)
        if payload is None or not isinstance(payload.get("results"), list):
            raise self._invalid_response("EU_FT_RESPONSE_SHAPE_INVALID")
        return dict(payload), len(content)

    def _to_source_item(
        self,
        *,
        result: Mapping[str, object],
        retrieved_at: datetime,
        request: ConnectorDiscoveryRequest,
    ) -> SourceItem | None:
        metadata = _mapping(result.get("metadata"))
        if metadata is None:
            return None
        record_type = _first(metadata, "type", maximum=16)
        status = _first(metadata, "status", maximum=32)
        if record_type not in _ALLOWED_TYPES or status not in _ALLOWED_STATUSES:
            return None

        identifier = _first(metadata, "identifier", maximum=160)
        title = _text(result.get("content"), maximum=1000) or _first(
            metadata, "title", maximum=1000
        )
        url = _canonical_topic_url(result.get("url")) or _canonical_topic_url(
            _first(metadata, "url", maximum=2048)
        )
        if identifier is None or title is None or url is None:
            return None
        if url.rsplit("/", 1)[-1].casefold() != identifier.casefold():
            return None

        selected: dict[str, object] = {
            "portal_reference": _text(result.get("reference"), maximum=120)
            or _first(metadata, "reference", maximum=120),
            "organizer": _first(metadata, "caName", maximum=500),
            "topic_identifier": identifier,
            "record_type_code": record_type,
            "status_code": status,
            "start_date": _first(metadata, "startDate", maximum=80),
            "deadline_date": _first(metadata, "deadlineDate", maximum=80),
            "deadline_model": _first(metadata, "deadlineModel", maximum=80),
            "call_identifier": _first(metadata, "callIdentifier", maximum=160),
            "call_title": _first(metadata, "callTitle", maximum=500),
            "framework_programme": _first(metadata, "frameworkProgramme", maximum=100),
            "types_of_action": _values(metadata.get("typesOfAction")),
            "keywords": _values(metadata.get("keywords")),
            "language": _first(metadata, "language", maximum=20) or "en",
            "required_attribution": _ATTRIBUTION,
            "data_scope": (
                "EU Funding & Tenders grant topics and cascade calls (types 1 and 8); "
                "only status codes 31094501 and 31094502 from SEDIA are queried."
            ),
        }
        snippet = json.dumps(
            selected,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        fingerprint = hashlib.sha256(
            json.dumps(
                {"title": title, "url": url, "metadata": selected},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        missing = {
            field
            for field, value in (
                ("deadline_date", selected["deadline_date"]),
                ("call_identifier", selected["call_identifier"]),
                ("types_of_action", selected["types_of_action"]),
            )
            if value is None or value == []
        }
        limitations = (
            "search_listing_metadata_only; no eligibility or applicant data inferred",
            "official_topic_page_review_required_for_description_and_application_conditions",
            "third_party_content_rights_must_be_checked_separately",
        )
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
                external_item_id=identifier,
                canonical_url=url,
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=snippet,
            author_label="European Commission Funding & Tenders Portal",
            content_type=self.content_type,
            language=LanguageCode(str(selected["language"])),
            completeness=CompletenessAssessment(
                missing_fields=frozenset(missing),
                limitations=limitations,
            ),
        )

    @staticmethod
    def _invalid_response(code: str) -> SourceConnectorFailure:
        return SourceConnectorFailure(
            code=code,
            operational_status=OperationalStatus.DEGRADED,
        )


__all__ = ["EUFundingTendersApiConnector"]
