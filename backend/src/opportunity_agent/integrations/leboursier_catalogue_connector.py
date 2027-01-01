"""Governed metadata-only connector for LeBoursier's public scholarship catalogue."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime
from html import unescape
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

_CATALOG_URL = "https://leboursier.net/bourses/"
_CATALOG_HOST = "leboursier.net"
_HTML = "text/html"
_MAX_RESPONSE_BYTES = 5 * 1024 * 1024
_MAX_PAGE_SIZE = 100
_MAX_ITEMS_IN_DOCUMENT = 500
_USER_AGENT = "EventLinkOpportunityAgent/0.1 (LeBoursier catalogue metadata integration)"
_ATTRIBUTION = (
    "Source : LeBoursier. Les informations sont des pistes de découverte ; "
    "consultez la publication officielle du programme avant toute candidature."
)
_LEVEL_CODES = frozenset(
    {
        "L",
        "M",
        "D",
        "R",
        "T",
        "S",
        "P",
        "LM",
        "LD",
        "MD",
        "LMD",
        "TL",
        "TM",
        "TD",
        "TLM",
        "TLD",
        "TMD",
        "TLMD",
        "CL",
        "CM",
        "CD",
        "CLM",
        "CLD",
        "CMD",
        "CLMD",
        "LIM",
        "LIMD",
        "LMID",
        "LMDR",
        "CLMDR",
        "PDR",
    }
)


def _clean_text(value: str | None, maximum: int = 500) -> str | None:
    if value is None:
        return None
    normalized = " ".join(unescape(value).split())
    return normalized[:maximum] or None


def _safe_https_url(value: str | None, *, require_catalog_host: bool = False) -> str | None:
    raw = _clean_text(value, 2048)
    if raw is None:
        return None
    try:
        parts = urlsplit(raw)
        if (
            parts.scheme.lower() != "https"
            or not parts.hostname
            or parts.username is not None
            or parts.password is not None
            or parts.port not in (None, 443)
        ):
            return None
        if require_catalog_host and parts.hostname.lower() not in {
            _CATALOG_HOST,
            "www." + _CATALOG_HOST,
        }:
            return None
        return canonicalize_http_url(raw)
    except ValueError:
        return None


def _iso_date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    candidate = value.strip()[:10]
    try:
        return date.fromisoformat(candidate)
    except ValueError:
        return None


def _json_object(value: str | None) -> dict[str, object] | None:
    if not value:
        return None
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return None
    return cast(dict[str, object], parsed) if isinstance(parsed, dict) else None


class _CatalogueParser(HTMLParser):
    """Extract only card titles, catalogue IDs, structured attributes and link labels."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.entries: list[dict[str, object]] = []
        self._current: dict[str, object] | None = None
        self._details_depth = 0
        self._in_summary = False
        self._in_strong = False
        self._in_anchor = False
        self._title_parts: list[str] = []
        self._anchor_parts: list[str] = []
        self._anchor_href: str | None = None
        self._links: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        tag = tag.lower()
        if tag == "details" and "la-entry" in (attributes.get("class") or "").split():
            if self._current is not None:
                self._finish_entry()
            self._current = {
                "dom_id": attributes.get("id") or "",
                "raw_data_app": attributes.get("data-app") or "",
            }
            self._details_depth = 1
            self._title_parts = []
            self._links = []
            return
        if self._current is None:
            return
        if tag == "details":
            self._details_depth += 1
        elif tag == "summary":
            self._in_summary = True
        elif tag == "strong" and self._in_summary:
            self._in_strong = True
        elif tag == "a":
            self._in_anchor = True
            self._anchor_href = attributes.get("href")
            self._anchor_parts = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._current is None:
            return
        if tag == "a" and self._in_anchor:
            label = _clean_text("".join(self._anchor_parts), 100)
            href = _safe_https_url(self._anchor_href)
            if label and href:
                self._links.append({"label": label, "url": href})
            self._in_anchor = False
            self._anchor_href = None
            self._anchor_parts = []
        elif tag == "strong" and self._in_strong:
            self._in_strong = False
        elif tag == "summary":
            self._in_summary = False
        elif tag == "details":
            self._details_depth -= 1
            if self._details_depth <= 0:
                self._finish_entry()

    def handle_data(self, data: str) -> None:
        if self._current is None:
            return
        if self._in_strong and self._in_summary:
            self._title_parts.append(data)
        if self._in_anchor:
            self._anchor_parts.append(data)

    def close(self) -> None:
        super().close()
        if self._current is not None:
            self._finish_entry()

    def _finish_entry(self) -> None:
        if self._current is None:
            return
        self._current["title"] = _clean_text("".join(self._title_parts), 300)
        self._current["links"] = tuple(self._links)
        self.entries.append(self._current)
        self._current = None
        self._details_depth = 0
        self._in_summary = False
        self._in_strong = False
        self._in_anchor = False


class LeBoursierCatalogueConnector:
    """Fetch a bounded HTML page but retain only factual catalogue metadata.

    Full page text, article guides, images, logos, and editorial descriptions are
    discarded. Every result links to its LeBoursier catalogue card and, separately,
    to the destination labelled "Site officiel". That destination is not assumed to
    be an application URL or to prove current eligibility.
    """

    connector_id = "leboursier-catalogue-web-v1"
    access_method = SourceAccessMethod.PUBLIC_WEB_PAGE
    content_type = _HTML
    supports_keyword_discovery = True
    health_operation = SourceOperation.DISCOVER
    health_purpose = "opportunity_discovery"
    discovery_required_operations = (SourceOperation.ANALYZE_CONTENT,)

    def __init__(
        self,
        *,
        source_id: EntityId,
        max_results_per_discovery: int = 25,
        request_timeout_seconds: float = 15.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_PAGE_SIZE:
            raise ValueError("LeBoursier page size must be between 1 and 100.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("LeBoursier timeout must be between 0 and 30 seconds.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected LeBoursier clients must disable redirects.")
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
        query = {
            "connector": self.connector_id,
            "version": 1,
            "keyword": request.keyword.casefold() if request.keyword else None,
            "limit": min(request.limit, self._max_results),
            "query_id": str(request.query_id) if request.query_id else None,
            "cursor_scope_id": str(request.cursor_scope_id) if request.cursor_scope_id else None,
        }
        return hashlib.sha256(
            json.dumps(query, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    async def check_health(self) -> ConnectorHealthResult:
        body, size, checked_at = await self._fetch_catalogue()
        entries = self._parse_entries(body)
        if len(entries) < 10:
            raise self._failure("LEBOURSIER_CATALOGUE_TOO_FEW_ENTRIES", OperationalStatus.DEGRADED)
        return ConnectorHealthResult(
            checked_at=checked_at,
            content_type=self.content_type,
            bytes_received=size,
        )

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        if request.start_record_num > 1_000_000:
            raise self._failure("LEBOURSIER_OFFSET_INVALID", OperationalStatus.DEGRADED)
        body, size, retrieved_at = await self._fetch_catalogue()
        entries = self._parse_entries(body)
        candidates = [
            item
            for entry in entries
            if (item := self._to_source_item(entry, retrieved_at, request)) is not None
        ]
        if request.keyword:
            needle = request.keyword.casefold()
            candidates = [
                item
                for item in candidates
                if needle
                in " ".join(
                    [
                        item.title or "",
                        str(json.loads(item.snippet or "{}").get("destination_country") or ""),
                        " ".join(json.loads(item.snippet or "{}").get("disciplines") or []),
                    ]
                ).casefold()
            ]
        total = len(candidates)
        page_size = min(request.limit, self._max_results)
        start = request.start_record_num
        page_items = candidates[start : start + page_size]
        ids = [item.identity.external_item_id for item in page_items]
        page_fingerprint = hashlib.sha256(
            json.dumps(ids, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        ).hexdigest()
        if ids and page_fingerprint == request.previous_page_fingerprint:
            raise self._failure("LEBOURSIER_PAGINATION_STALLED", OperationalStatus.DEGRADED)
        next_start = start + len(page_items)
        if next_start >= total or not page_items:
            next_start = 0
        pagination = ConnectorPagination(
            query_fingerprint=self.discovery_cursor_key(request),
            expected_start_record_num=start,
            page_start_record_num=start,
            next_start_record_num=next_start,
            total_results=total,
            page_size=len(page_items),
            page_fingerprint=page_fingerprint,
        )
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved_at,
            content_type=self.content_type,
            bytes_received=size,
            items=tuple(page_items),
            pagination=pagination,
        )

    async def _fetch_catalogue(self) -> tuple[bytes, int, datetime]:
        headers = {"Accept": "text/html", "User-Agent": _USER_AGENT}
        try:
            async with self._client.stream("GET", _CATALOG_URL, headers=headers) as response:
                if response.status_code == 429:
                    raise self._failure("LEBOURSIER_RATE_LIMITED", OperationalStatus.RATE_LIMITED)
                if response.status_code in {401, 403}:
                    raise self._failure("LEBOURSIER_ACCESS_DENIED", OperationalStatus.AUTH_REQUIRED)
                if response.status_code >= 500:
                    raise self._failure(
                        "LEBOURSIER_UPSTREAM_UNAVAILABLE", OperationalStatus.UNAVAILABLE
                    )
                if 300 <= response.status_code < 400:
                    raise self._failure("LEBOURSIER_REDIRECT_REJECTED", OperationalStatus.DEGRADED)
                if response.status_code >= 400:
                    raise self._failure("LEBOURSIER_HTTP_REJECTED", OperationalStatus.DEGRADED)
                media_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if media_type != _HTML:
                    raise self._failure(
                        "LEBOURSIER_CONTENT_TYPE_INVALID", OperationalStatus.DEGRADED
                    )
                length = response.headers.get("content-length")
                if length is not None and (
                    not length.isdigit() or int(length) > _MAX_RESPONSE_BYTES
                ):
                    raise self._failure("LEBOURSIER_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED)
                body = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32768):
                    body.extend(chunk)
                    if len(body) > _MAX_RESPONSE_BYTES:
                        raise self._failure(
                            "LEBOURSIER_RESPONSE_TOO_LARGE", OperationalStatus.DEGRADED
                        )
        except SourceConnectorFailure:
            raise
        except httpx.RequestError as error:
            raise self._failure(
                "LEBOURSIER_TRANSPORT_UNAVAILABLE", OperationalStatus.UNAVAILABLE
            ) from error
        return bytes(body), len(body), datetime.now(UTC)

    @staticmethod
    def _parse_entries(body: bytes) -> list[dict[str, object]]:
        try:
            decoded = body.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise LeBoursierCatalogueConnector._failure(
                "LEBOURSIER_HTML_INVALID_ENCODING", OperationalStatus.DEGRADED
            ) from error
        if "la-entry" not in decoded or "lb-nb-appels" not in decoded:
            raise LeBoursierCatalogueConnector._failure(
                "LEBOURSIER_CATALOGUE_SHAPE_INVALID", OperationalStatus.DEGRADED
            )
        parser = _CatalogueParser()
        try:
            parser.feed(decoded)
            parser.close()
        except Exception as error:
            raise LeBoursierCatalogueConnector._failure(
                "LEBOURSIER_HTML_PARSE_FAILED", OperationalStatus.DEGRADED
            ) from error
        if not parser.entries or len(parser.entries) > _MAX_ITEMS_IN_DOCUMENT:
            raise LeBoursierCatalogueConnector._failure(
                "LEBOURSIER_ENTRY_COUNT_INVALID", OperationalStatus.DEGRADED
            )
        return parser.entries

    def _to_source_item(
        self,
        entry: dict[str, object],
        retrieved_at: datetime,
        request: ConnectorDiscoveryRequest,
    ) -> SourceItem | None:
        dom_id = _clean_text(
            entry.get("dom_id") if isinstance(entry.get("dom_id"), str) else None, 120
        )
        data = _json_object(
            entry.get("raw_data_app") if isinstance(entry.get("raw_data_app"), str) else None
        )
        title = _clean_text(
            entry.get("title") if isinstance(entry.get("title"), str) else None, 300
        )
        if (
            not dom_id
            or not re.fullmatch(r"appel-[a-zA-Z0-9-]{2,120}", dom_id)
            or data is None
            or not title
        ):
            return None
        external_id = _clean_text(data.get("id") if isinstance(data.get("id"), str) else None, 100)
        if not external_id or not re.fullmatch(r"[a-zA-Z0-9-]{2,100}", external_id):
            return None
        if data.get("mode") != "appel":
            return None
        end_value = data.get("e")
        end_epoch = (
            end_value
            if isinstance(end_value, int) and not isinstance(end_value, bool) and end_value > 0
            else None
        )
        if end_epoch is not None and end_epoch < int(retrieved_at.timestamp()):
            return None
        dates = data.get("dates") if isinstance(data.get("dates"), list) else []
        deadline = _iso_date(dates[-1]) if dates else None
        country = _clean_text(data.get("c") if isinstance(data.get("c"), str) else None, 120)
        level = _clean_text(data.get("lv") if isinstance(data.get("lv"), str) else None, 24)
        if level is not None and level not in _LEVEL_CODES:
            level = None
        disciplines: list[str] = []
        raw_disciplines = data.get("disc")
        if isinstance(raw_disciplines, list):
            for row in raw_disciplines[:40]:
                if isinstance(row, list):
                    for raw_label in row[:2]:
                        label = _clean_text(raw_label if isinstance(raw_label, str) else None, 100)
                        if label and label not in disciplines:
                            disciplines.append(label)
        links = entry.get("links") if isinstance(entry.get("links"), tuple) else ()
        official_url: str | None = None
        for link in links:
            if not isinstance(link, dict):
                continue
            if str(link.get("label") or "").casefold() == "site officiel":
                official_url = _safe_https_url(
                    link.get("url") if isinstance(link.get("url"), str) else None
                )
                if official_url:
                    break
        card_url = f"{_CATALOG_URL}#{dom_id}"
        metadata: dict[str, object] = {
            "provider": "LeBoursier",
            "source_kind": "third_party_scholarship_catalogue",
            "catalogue_item_id": external_id,
            "catalogue_item_url": card_url,
            "official_source_url": official_url,
            "destination_country": country,
            "education_level_code": level,
            "disciplines": disciplines,
            "campaign_start_date": _iso_date(data.get("dates")[0]).isoformat()
            if isinstance(data.get("dates"), list)
            and data.get("dates")
            and _iso_date(data.get("dates")[0])
            else None,
            "source_deadline_date": deadline.isoformat() if deadline else None,
            "source_deadline_epoch": end_epoch,
            "source_checked_at": datetime.fromtimestamp(data["check"], UTC).isoformat()
            if isinstance(data.get("check"), int)
            and not isinstance(data.get("check"), bool)
            and data["check"] > 0
            else None,
            "source_catalogue_status": "DEADLINE_NOT_SPECIFIED"
            if end_epoch is None
            else "WITHIN_LISTED_DATE_WINDOW",
            "required_attribution": _ATTRIBUTION,
            "data_limitations": [
                "LeBoursier est une source de découverte secondaire, pas l'organisme financeur.",
                "Le pays de destination n'établit pas l'éligibilité par nationalité ou résidence.",
                "Le lien Site officiel n'est pas assimilé à un lien direct de candidature.",
                (
                    "Les descriptions éditoriales, guides, images, logos et textes intégraux "
                    "ne sont pas conservés."
                ),
            ],
        }
        fingerprint = hashlib.sha256(
            json.dumps(
                {"title": title, "metadata": metadata},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        missing = {
            key
            for key, value in (
                ("official_source_url", official_url),
                ("destination_country", country),
                ("education_level_code", level),
                ("disciplines", disciplines),
                ("source_deadline_date", deadline),
            )
            if value is None or value == []
        }
        provenance = SourceProvenance(
            source_id=self._source_id,
            connector_id=self.connector_id,
            original_url=card_url,
            retrieved_at=retrieved_at,
            query_id=request.query_id,
            job_id=request.job_id,
        )
        return SourceItem.create(
            identity=SourceIdentity(
                source_id=self._source_id, external_item_id=external_id, canonical_url=card_url
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
            normalized_text=None,
            author_label="LeBoursier",
            content_type=self.content_type,
            published_at=None,
            source_updated_at=None,
            completeness=CompletenessAssessment(
                missing_fields=frozenset(missing),
                limitations=(
                    "leboursier_catalogue_facts_only",
                    "secondary_source_requires_official_program_verification",
                    "official_destination_is_not_an_application_url",
                    "no_full_text_images_or_logos_retained",
                ),
            ),
        )

    @staticmethod
    def _failure(code: str, status: OperationalStatus) -> SourceConnectorFailure:
        return SourceConnectorFailure(code=code, operational_status=status)


__all__ = ["LeBoursierCatalogueConnector"]
