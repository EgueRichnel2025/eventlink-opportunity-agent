"""Governed, bounded connector for public ANPE SIC@ partner job offers."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from datetime import UTC, date, datetime
from html import unescape
from html.parser import HTMLParser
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

_API_BASE = "https://sica-api.anpe.bj/api"
_LIST_PATH = "/offresExternes/published"
_DETAIL_PATH = "/offresExternes/pushised/one/{offer_id}"
_PUBLIC_DETAIL_URL = "https://sica.anpe.bj/portail-offre-details/{offer_id}"
_PUBLIC_LIST_URL = "https://sica.anpe.bj/portail-offres-externe"
_JSON_CONTENT_TYPE = "application/json"
_MAX_RESPONSE_BYTES = 2 * 1024 * 1024
_MAX_PAGE_SIZE = 10
_MAX_DESCRIPTION_CHARS = 1200
_EMAIL_ADDRESS = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
_LABELLED_PHONE = re.compile(
    r"\b(?:t[ée]l(?:[ée]phone)?|telephone|mobile|portable|whatsapp|contact)\s*"
    r"(?:[:=]|au)?\s*\+?[\d\s()./-]{7,}",
    re.I,
)
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (public ANPE SIC@ partner-offer relay)"
_ATTRIBUTION = (
    "Source : ANPE Bénin — SIC@. Offre partenaire relayée depuis la plateforme officielle. "
    "Selon les mentions légales de SIC@, les offres partenaires sont publiées sous la "
    "responsabilité de leurs auteurs. Consulter la publication originale avant toute candidature."
)


def _mapping(value: object) -> Mapping[str, object] | None:
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object, *, maximum: int = 1000) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = unescape(value).strip()
    return normalized[:maximum] or None


def _first_text(mapping: Mapping[str, object], *keys: str, maximum: int = 1000) -> str | None:
    for key in keys:
        result = _text(mapping.get(key), maximum=maximum)
        if result is not None:
            return result
    return None


def _label(value: object) -> str | None:
    direct = _text(value, maximum=160)
    if direct is not None:
        return direct
    item = _mapping(value)
    if item is None:
        return None
    return _first_text(item, "nom", "libelle", "description", "name", "code", maximum=160)


def _labels(value: object, *, maximum_items: int = 15) -> list[str]:
    if not isinstance(value, list):
        return []
    results: list[str] = []
    for entry in cast(list[object], value)[:maximum_items]:
        label = _label(entry)
        if label is not None and label not in results:
            results.append(label)
    return results


class _VisibleTextParser(HTMLParser):
    """Extract a bounded visible-text excerpt without preserving markup."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._hidden_depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style"}:
            self._hidden_depth += 1
        elif tag.lower() in {"p", "div", "br", "li", "h1", "h2", "h3"} and not self._hidden_depth:
            self._parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style"} and self._hidden_depth:
            self._hidden_depth -= 1
        elif tag.lower() in {"p", "div", "li", "h1", "h2", "h3"} and not self._hidden_depth:
            self._parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self._hidden_depth:
            self._parts.append(data)

    def visible_text(self) -> str | None:
        normalized = " ".join(" ".join(self._parts).split())
        return normalized[:_MAX_DESCRIPTION_CHARS] or None


def _description_excerpt(value: object) -> str | None:
    html_value = _text(value, maximum=100_000)
    if html_value is None:
        return None
    parser = _VisibleTextParser()
    parser.feed(html_value)
    visible = parser.visible_text()
    if visible is None:
        return None
    visible = _EMAIL_ADDRESS.sub("[adresse e-mail masquée]", visible)
    visible = _LABELLED_PHONE.sub("[numéro de téléphone masqué]", visible)
    return visible[:_MAX_DESCRIPTION_CHARS]


def _parse_date(value: object) -> date | None:
    """Retain calendar dates only; SIC@ timestamps have no explicit timezone."""
    text = _text(value, maximum=80)
    if text is None:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _positive_integer(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.isdigit():
        parsed = int(value)
        return parsed if parsed > 0 else None
    return None


class AnpeSicaApiConnector:
    """Read SIC@ public partner offers and a bounded subset of their details.

    The connector calls only fixed first-party SIC@ JSON endpoints. It does not
    accept URLs from listings, follow redirects, fetch attached documents, or read
    candidate/employer accounts. Detail text is reduced to a short visible excerpt;
    personal contact fields and partner attachment URLs are deliberately omitted.
    """

    connector_id = "anpe-sica-partner-offers-api-v1"
    access_method = SourceAccessMethod.OFFICIAL_API
    content_type = _JSON_CONTENT_TYPE
    supports_keyword_discovery = False
    health_operation = SourceOperation.DISCOVER
    health_purpose = "opportunity_discovery"
    discovery_required_operations = (SourceOperation.FETCH_DETAILS,)

    def __init__(
        self,
        *,
        source_id: EntityId,
        max_results_per_discovery: int = 5,
        request_timeout_seconds: float = 12.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_PAGE_SIZE:
            raise ValueError("ANPE SIC@ result limit must be between 1 and 10.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("ANPE SIC@ timeout must be between 0 and 30 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected ANPE SIC@ HTTP clients must disable redirects.")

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
        page_size = min(request.limit, self._max_results)
        query = {
            "connector": self.connector_id,
            "query_version": 1,
            "collection": "partner-offers",
            "page_size": page_size,
            "query_id": str(request.query_id) if request.query_id is not None else None,
            "cursor_scope_id": (
                str(request.cursor_scope_id) if request.cursor_scope_id is not None else None
            ),
        }
        return hashlib.sha256(
            json.dumps(query, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    async def check_health(self) -> ConnectorHealthResult:
        payload, byte_count = await self._get_json(
            f"{_API_BASE}{_LIST_PATH}",
            params={"page": 0, "size": 1},
            allow_not_found=False,
        )
        assert payload is not None
        self._validate_listing_payload(payload, expected_page=0, page_size=1)
        return ConnectorHealthResult(
            checked_at=datetime.now(UTC),
            content_type=self.content_type,
            bytes_received=byte_count,
        )

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        page_size = min(request.limit, self._max_results)
        if request.start_record_num % page_size != 0:
            raise ValueError("ANPE SIC@ cursor must be aligned to the configured page size.")
        page_number = request.start_record_num // page_size
        query_fingerprint = self.discovery_cursor_key(request)
        payload, total_bytes = await self._get_json(
            f"{_API_BASE}{_LIST_PATH}",
            params={"page": page_number, "size": page_size},
            allow_not_found=False,
        )
        assert payload is not None
        raw_items, total_results = self._validate_listing_payload(
            payload,
            expected_page=page_number,
            page_size=page_size,
        )
        if request.start_record_num < total_results and not raw_items:
            raise SourceConnectorFailure(
                code="ANPE_SICA_EMPTY_PAGE_BEFORE_TOTAL",
                operational_status=OperationalStatus.DEGRADED,
            )

        retrieved_at = datetime.now(UTC)
        identities: list[int] = []
        items: list[SourceItem] = []
        for raw_item in raw_items:
            listing_item = _mapping(raw_item)
            if listing_item is None:
                continue
            offer_id = _positive_integer(listing_item.get("id"))
            reference = _text(listing_item.get("reference"), maximum=120)
            title = _text(listing_item.get("intitule"), maximum=500)
            if offer_id is None or reference is None or title is None:
                continue
            identities.append(offer_id)
            detail, detail_bytes = await self._get_json(
                f"{_API_BASE}{_DETAIL_PATH.format(offer_id=offer_id)}",
                allow_not_found=True,
            )
            total_bytes += detail_bytes
            merged = dict(listing_item)
            if detail is not None:
                detail_id = _positive_integer(detail.get("id"))
                detail_reference = _text(detail.get("reference"), maximum=120)
                if detail_id != offer_id or detail_reference != reference:
                    raise self._invalid_response("ANPE_SICA_DETAIL_IDENTITY_MISMATCH")
                merged.update(detail)
            items.append(
                self._to_source_item(
                    data=merged,
                    offer_id=offer_id,
                    reference=reference,
                    title=title,
                    retrieved_at=retrieved_at,
                    request=request,
                    detail_available=detail is not None,
                )
            )

        page_fingerprint = hashlib.sha256(
            json.dumps(identities, separators=(",", ":")).encode("ascii")
        ).hexdigest()
        if identities and page_fingerprint == request.previous_page_fingerprint:
            raise SourceConnectorFailure(
                code="ANPE_SICA_PAGINATION_STALLED",
                operational_status=OperationalStatus.DEGRADED,
            )

        page_end = request.start_record_num + len(raw_items)
        next_start = 0 if not raw_items or page_end >= total_results else page_end
        pagination = ConnectorPagination(
            query_fingerprint=query_fingerprint,
            expected_start_record_num=request.start_record_num,
            page_start_record_num=request.start_record_num,
            next_start_record_num=next_start,
            total_results=total_results,
            page_size=len(raw_items),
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
    def _validate_listing_payload(
        payload: Mapping[str, object], *, expected_page: int, page_size: int
    ) -> tuple[list[object], int]:
        raw_items_value = payload.get("content")
        total_results = payload.get("totalElements")
        returned_page = payload.get("number")
        if (
            isinstance(total_results, bool)
            or not isinstance(total_results, int)
            or total_results < 0
        ):
            raise AnpeSicaApiConnector._invalid_response("ANPE_SICA_TOTAL_RESULTS_INVALID")
        if isinstance(returned_page, bool) or returned_page != expected_page:
            raise AnpeSicaApiConnector._invalid_response("ANPE_SICA_PAGE_NUMBER_MISMATCH")
        if not isinstance(raw_items_value, list):
            raise AnpeSicaApiConnector._invalid_response("ANPE_SICA_LISTING_SHAPE_INVALID")
        raw_items = cast(list[object], raw_items_value)
        if len(raw_items) > page_size:
            raise AnpeSicaApiConnector._invalid_response("ANPE_SICA_LISTING_SHAPE_INVALID")
        page_end = expected_page * page_size + len(raw_items)
        if page_end > total_results:
            raise AnpeSicaApiConnector._invalid_response("ANPE_SICA_PAGE_EXCEEDS_TOTAL")
        if raw_items and len(raw_items) < page_size and page_end < total_results:
            raise AnpeSicaApiConnector._invalid_response("ANPE_SICA_PARTIAL_PAGE_BEFORE_TOTAL")
        return raw_items, total_results

    async def _get_json(
        self,
        url: str,
        *,
        params: Mapping[str, int] | None = None,
        allow_not_found: bool,
    ) -> tuple[dict[str, object] | None, int]:
        headers = {"Accept": _JSON_CONTENT_TYPE, "User-Agent": _USER_AGENT}
        try:
            async with self._http_client.stream(
                "GET", url, params=params, headers=headers
            ) as response:
                if response.status_code in {404, 410} and allow_not_found:
                    return None, 0
                if response.status_code >= 400:
                    raise self._http_failure(response.status_code)
                media_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if media_type != _JSON_CONTENT_TYPE:
                    raise self._invalid_response("ANPE_SICA_CONTENT_TYPE_INVALID")
                length_header = response.headers.get("content-length")
                if length_header is not None:
                    try:
                        declared_length = int(length_header)
                    except ValueError as error:
                        raise self._invalid_response("ANPE_SICA_CONTENT_LENGTH_INVALID") from error
                    if declared_length < 0 or declared_length > _MAX_RESPONSE_BYTES:
                        raise self._invalid_response("ANPE_SICA_RESPONSE_TOO_LARGE")
                content = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32 * 1024):
                    content.extend(chunk)
                    if len(content) > _MAX_RESPONSE_BYTES:
                        raise self._invalid_response("ANPE_SICA_RESPONSE_TOO_LARGE")
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as error:
            raise SourceConnectorFailure(
                code="ANPE_SICA_TRANSPORT_UNAVAILABLE",
                operational_status=OperationalStatus.UNAVAILABLE,
            ) from error

        if not content:
            raise self._invalid_response("ANPE_SICA_RESPONSE_EMPTY")
        try:
            decoded = json.loads(content)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise self._invalid_response("ANPE_SICA_JSON_INVALID") from error
        payload = _mapping(decoded)
        if payload is None:
            raise self._invalid_response("ANPE_SICA_RESPONSE_SHAPE_INVALID")
        return dict(payload), len(content)

    def _to_source_item(
        self,
        *,
        data: Mapping[str, object],
        offer_id: int,
        reference: str,
        title: str,
        retrieved_at: datetime,
        request: ConnectorDiscoveryRequest,
        detail_available: bool,
    ) -> SourceItem:
        employer = _first_text(data, "entreprise", maximum=300)
        deadline = _text(data.get("dateEch"), maximum=80)
        closure_date = _text(data.get("dateCloture"), maximum=80)
        publication_start = _text(data.get("dateDebutPub"), maximum=80)
        publication_end = _text(data.get("dateFinPub"), maximum=80)
        effective_date = _text(data.get("dateEff"), maximum=80)
        location = _first_text(data, "lieu", maximum=300)
        department = _label(data.get("departement"))
        commune = _label(data.get("commune"))
        nature = _mapping(data.get("nature"))
        contract_type = (
            _first_text(nature, "description", "code", maximum=160) if nature is not None else None
        )
        description = _description_excerpt(data.get("descriptionTache"))
        responsibilities = _description_excerpt(data.get("tachesEtResponsabilites"))
        description_excerpt = description or responsibilities
        experience_value = data.get("annExp")
        experience = (
            str(experience_value)
            if type(experience_value) is int and experience_value >= 0
            else _text(experience_value, maximum=40)
        )
        experience_unit = _text(data.get("uniteExperience"), maximum=40)
        experience_label = (
            f"{experience} {experience_unit.lower()}"
            if experience is not None and experience_unit is not None
            else experience
        )

        selected: dict[str, object] = {
            "offer_id": offer_id,
            "reference": reference,
            "collection": "partner_offers",
            "publisher": "ANPE Bénin — SIC@",
            "publisher_responsibility": "partner_author",
            "employer": employer,
            "publication_status": _text(data.get("status"), maximum=40),
            "offer_type": _text(data.get("typeOffre"), maximum=80),
            "application_deadline": deadline,
            "source_closure_date": closure_date,
            "publication_start": publication_start,
            "publication_end": publication_end,
            "effective_date": effective_date,
            "location": location,
            "department": department,
            "commune": commune,
            "number_of_positions": data.get("nombre")
            if isinstance(data.get("nombre"), int)
            else None,
            "minimum_age": data.get("ageMin") if isinstance(data.get("ageMin"), int) else None,
            "maximum_age": data.get("ageMax") if isinstance(data.get("ageMax"), int) else None,
            "experience": experience_label,
            "education_levels": _labels(data.get("niveaus")),
            "professional_fields": _labels(data.get("domaines")),
            "sector": _label(data.get("secteurOffre")),
            "contract_type": contract_type,
            "work_schedule": _text(data.get("dureeHebdomadaire"), maximum=80),
            "description_excerpt": description_excerpt,
            "detail_available": detail_available,
            "attachment_available": bool(
                _text(data.get("urlImage"), maximum=500)
                or _text(data.get("fullPhotoUrl"), maximum=500)
            ),
            "official_detail_url": _PUBLIC_DETAIL_URL.format(offer_id=offer_id),
            "official_listing_url": _PUBLIC_LIST_URL,
            "required_attribution": _ATTRIBUTION,
            "data_limitations": [
                "Les offres partenaires sont publiées sous la responsabilité de leurs auteurs.",
                "Le statut de publication SIC@ ne prouve pas que les candidatures "
                "sont encore ouvertes.",
                "Les dates sont conservées telles que publiées; leur fuseau horaire "
                "n'est pas interprété.",
                "Les pièces jointes, coordonnées personnelles et données de compte "
                "ne sont pas collectées.",
            ],
        }
        snippet = json.dumps(
            selected,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        fingerprint = hashlib.sha256(
            json.dumps(
                {"title": title, "url": selected["official_detail_url"], "metadata": selected},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        missing = {
            field
            for field, value in (
                ("employer", employer),
                ("application_deadline", deadline),
                ("location", location or department or commune),
                ("education_levels", selected["education_levels"]),
                ("description_excerpt", description_excerpt),
            )
            if value is None or value == []
        }
        limitations = (
            "partner_offer_relayed_by_anpe_sica; "
            "content_responsibility_remains_with_partner_author",
            "published_status_is_not_application_open_status; "
            "dates_are_not_interpreted_without_timezone",
            "metadata_only_with_short_description_excerpt; "
            "attachments_and_personal_contacts_not_collected",
        )
        detail_url = str(selected["official_detail_url"])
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
                external_item_id=str(offer_id),
                canonical_url=detail_url,
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=snippet,
            author_label="ANPE Bénin — SIC@",
            content_type=self.content_type,
            language=LanguageCode("fr"),
            published_at=_parse_date(publication_start),
            source_updated_at=_parse_date(data.get("lastModifiedDate")),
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

    @staticmethod
    def _http_failure(status_code: int) -> SourceConnectorFailure:
        if status_code in {401, 403}:
            status = OperationalStatus.AUTH_REQUIRED
            code = "ANPE_SICA_AUTHORIZATION_REQUIRED"
        elif status_code == 429:
            status = OperationalStatus.RATE_LIMITED
            code = "ANPE_SICA_RATE_LIMITED"
        elif status_code >= 500:
            status = OperationalStatus.UNAVAILABLE
            code = "ANPE_SICA_SERVER_UNAVAILABLE"
        else:
            status = OperationalStatus.DEGRADED
            code = "ANPE_SICA_HTTP_RESPONSE_REJECTED"
        return SourceConnectorFailure(code=code, operational_status=status)


__all__ = ["AnpeSicaApiConnector"]
