"""Bounded RSS 2.0 and Atom feed connector with no implicit authorization."""

from __future__ import annotations

import hashlib
import html
import ipaddress
import json
import re
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import TYPE_CHECKING
from urllib.parse import urlsplit
from xml.etree import ElementTree

import httpx

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
    ConnectorDiscoveryResult,
    ConnectorHealthResult,
)
from opportunity_agent.application.errors.source_connector_failure import SourceConnectorFailure
from opportunity_agent.domain.shared.errors import InvalidValueObject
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
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    SourceIdentity,
    canonicalize_http_url,
)
from opportunity_agent.domain.source_items.value_objects.source_provenance import (
    SourceProvenance,
)
from opportunity_agent.integrations.common.http.public_network_transport import (
    PublicNetworkAsyncHTTPTransport,
    configured_egress_proxy_url,
)

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

_ALLOWED_FEED_TYPES = frozenset(
    {"application/rss+xml", "application/atom+xml", "application/xml", "text/xml"}
)
_MAX_HEALTH_BYTES = 256 * 1024
_MAX_FEED_BYTES = 2 * 1024 * 1024
_MAX_NORMALIZED_TEXT = 50_000
_DOCTYPE_OR_ENTITY = re.compile(rb"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


class _VisibleTextParser(HTMLParser):
    """Extract visible text while dropping script/style blocks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._hidden_depth = 0
        self._parts: list[str] = []
        self._anchor_stack: list[tuple[str, list[str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        normalized_tag = tag.lower()
        if normalized_tag in {"script", "style"}:
            self._hidden_depth += 1
        elif normalized_tag == "a" and not self._hidden_depth:
            href = next((value for name, value in attrs if name.lower() == "href"), None)
            if href and _is_http_url(href):
                self._anchor_stack.append((href.strip(), []))

    def handle_endtag(self, tag: str) -> None:
        normalized_tag = tag.lower()
        if normalized_tag in {"script", "style"} and self._hidden_depth:
            self._hidden_depth -= 1
        elif normalized_tag == "a" and self._anchor_stack and not self._hidden_depth:
            href, label_parts = self._anchor_stack.pop()
            label = " ".join(" ".join(label_parts).split())
            if re.search(r"\b(?:apply|application|submit)\b", label, re.IGNORECASE):
                self._parts.append(f" Application: {href} ")
        elif normalized_tag in {"p", "br", "div", "li"} and not self._hidden_depth:
            self._parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self._hidden_depth:
            self._parts.append(data)
            for _, label_parts in self._anchor_stack:
                label_parts.append(data)

    def text(self) -> str:
        return " ".join(" ".join(self._parts).split())


def _local_name(element: Element) -> str:
    return element.tag.rsplit("}", 1)[-1].lower()


def _child_text(element: Element, *names: str) -> str | None:
    wanted = {name.lower() for name in names}
    for child in element:
        if _local_name(child) in wanted:
            value = "".join(child.itertext()).strip()
            if value:
                return value
    return None


def _visible_text(value: str | None) -> str | None:
    if not value:
        return None
    parser = _VisibleTextParser()
    parser.feed(html.unescape(value))
    result = parser.text()
    return result or None


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed: datetime | None = None
    try:
        parsed = parsedate_to_datetime(value)
    except TypeError, ValueError, OverflowError:
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _is_http_url(value: str | None) -> bool:
    if not value:
        return False
    try:
        parts = urlsplit(value.strip())
        return parts.scheme.lower() in {"http", "https"} and bool(parts.hostname)
    except ValueError:
        return False


class RssFeedConnector:
    """Read one operator-configured RSS or Atom endpoint.

    The endpoint is trusted deployment configuration, not a field from a discovery
    request. HTTPS is required by default; redirects and environment proxy settings
    are disabled. The default transport resolves once, rejects any private/reserved
    DNS answer, and pins the socket to a verified globally routable address. An
    injected HTTP client is an explicit trusted override of that default transport.
    """

    connector_id = "rss-atom-feed-v1"
    access_method = SourceAccessMethod.PUBLIC_FEED
    supports_keyword_discovery = False
    health_operation = SourceOperation.CHECK_HEALTH
    health_purpose = "source_health_monitoring"
    discovery_required_operations: tuple[SourceOperation, ...] = ()

    def __init__(
        self,
        *,
        source_id: EntityId,
        feed_url: str,
        content_type: str = "application/rss+xml",
        allow_insecure_http: bool = False,
        request_timeout_seconds: float = 8.0,
        max_feed_bytes: int = _MAX_FEED_BYTES,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._source_id = source_id
        self._feed_url = self.validate_feed_url(feed_url, allow_insecure_http)
        normalized_content_type = content_type.strip().lower()
        if normalized_content_type not in _ALLOWED_FEED_TYPES:
            raise ValueError("Unsupported feed MIME type.")
        if not 0 < request_timeout_seconds <= 30:
            raise ValueError("Connector timeout must be between 0 and 30 seconds.")
        if not 1024 <= max_feed_bytes <= 10 * 1024 * 1024:
            raise ValueError("Feed response limit must be between 1 KiB and 10 MiB.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected feed HTTP clients must disable redirects.")

        self._content_type = normalized_content_type
        self._max_feed_bytes = max_feed_bytes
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

    @property
    def content_type(self) -> str:
        return self._content_type

    async def aclose(self) -> None:
        """Close only the HTTP client created by this adapter."""
        if self._owns_http_client:
            await self._http_client.aclose()

    def discovery_cursor_key(self, request: ConnectorDiscoveryRequest) -> str | None:
        """RSS feeds are read as complete bounded documents and need no offset cursor."""
        return None

    async def check_health(self) -> ConnectorHealthResult:
        """GET and validate the feed root without extracting or storing publications."""
        document, media_type, fetched_at, byte_count = await self._fetch(
            max_bytes=_MAX_HEALTH_BYTES
        )
        root = self._parse_root(document)
        self._validate_feed_root(root)
        return ConnectorHealthResult(
            checked_at=fetched_at,
            content_type=media_type,
            bytes_received=byte_count,
        )

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        """Fetch a bounded response and normalize valid RSS items or Atom entries."""
        document, media_type, retrieved_at, byte_count = await self._fetch(
            max_bytes=self._max_feed_bytes
        )
        root = self._parse_root(document)
        entries = self._entries(root)
        publications: list[SourceItem] = []
        seen: set[tuple[str | None, str | None]] = set()
        for entry in entries:
            item = self._to_source_item(entry, retrieved_at, request)
            if item is None:
                continue
            identity_key = (
                item.identity.external_item_id,
                item.identity.canonical_url,
            )
            if identity_key in seen:
                continue
            seen.add(identity_key)
            publications.append(item)
            if len(publications) >= request.limit:
                break
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=retrieved_at,
            content_type=media_type,
            bytes_received=byte_count,
            items=tuple(publications),
        )

    async def _fetch(self, *, max_bytes: int) -> tuple[bytes, str, datetime, int]:
        headers = {
            "Accept": self._content_type,
            "User-Agent": "EventLinkOpportunityAgent/0.1 (public-feed-discovery)",
        }
        try:
            async with self._http_client.stream("GET", self._feed_url, headers=headers) as response:
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError as error:
                    raise self._http_failure(error.response.status_code) from error

                media_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if media_type != self._content_type:
                    raise SourceConnectorFailure(
                        code="FEED_CONTENT_TYPE_MISMATCH",
                        operational_status=OperationalStatus.DEGRADED,
                    )
                length_header = response.headers.get("content-length")
                if length_header is not None:
                    try:
                        declared_length = int(length_header)
                    except ValueError as error:
                        raise SourceConnectorFailure(
                            code="FEED_CONTENT_LENGTH_INVALID",
                            operational_status=OperationalStatus.DEGRADED,
                        ) from error
                    if declared_length < 0 or declared_length > max_bytes:
                        raise SourceConnectorFailure(
                            code="FEED_RESPONSE_TOO_LARGE",
                            operational_status=OperationalStatus.DEGRADED,
                        )

                content = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=32 * 1024):
                    content.extend(chunk)
                    if len(content) > max_bytes:
                        raise SourceConnectorFailure(
                            code="FEED_RESPONSE_TOO_LARGE",
                            operational_status=OperationalStatus.DEGRADED,
                        )
        except SourceConnectorFailure:
            raise
        except httpx.HTTPStatusError as error:
            raise self._http_failure(error.response.status_code) from error
        except httpx.RequestError as error:
            raise SourceConnectorFailure(
                code="FEED_TRANSPORT_UNAVAILABLE",
                operational_status=OperationalStatus.UNAVAILABLE,
            ) from error

        if not content:
            raise SourceConnectorFailure(
                code="FEED_RESPONSE_EMPTY",
                operational_status=OperationalStatus.DEGRADED,
            )
        return bytes(content), media_type, datetime.now(UTC), len(content)

    @staticmethod
    def _http_failure(status_code: int) -> SourceConnectorFailure:
        if status_code in {401, 403}:
            status = OperationalStatus.AUTH_REQUIRED
            code = "FEED_AUTHORIZATION_REQUIRED"
        elif status_code == 429:
            status = OperationalStatus.RATE_LIMITED
            code = "FEED_RATE_LIMITED"
        elif status_code >= 500:
            status = OperationalStatus.UNAVAILABLE
            code = "FEED_SERVER_UNAVAILABLE"
        else:
            status = OperationalStatus.DEGRADED
            code = "FEED_HTTP_RESPONSE_REJECTED"
        return SourceConnectorFailure(code=code, operational_status=status)

    @staticmethod
    def _parse_root(document: bytes) -> Element:
        dtd_scan = document.replace(bytes((0,)), b"")
        if _DOCTYPE_OR_ENTITY.search(dtd_scan):
            raise SourceConnectorFailure(
                code="FEED_XML_DTD_FORBIDDEN",
                operational_status=OperationalStatus.DEGRADED,
            )
        try:
            root = ElementTree.fromstring(document)
        except ElementTree.ParseError as error:
            raise SourceConnectorFailure(
                code="FEED_XML_INVALID",
                operational_status=OperationalStatus.DEGRADED,
            ) from error
        return root

    def _validate_feed_root(self, root: Element) -> None:
        name = _local_name(root)
        if self._content_type == "application/atom+xml":
            valid = name == "feed"
        else:
            valid = name == "rss" and any(_local_name(child) == "channel" for child in root)
        if not valid:
            raise SourceConnectorFailure(
                code="FEED_DOCUMENT_SHAPE_INVALID",
                operational_status=OperationalStatus.DEGRADED,
            )

    def _entries(self, root: Element) -> list[Element]:
        self._validate_feed_root(root)
        if _local_name(root) == "feed":
            inherited_language = root.attrib.get(_XML_LANG)
            entries = [child for child in root if _local_name(child) == "entry"]
            if inherited_language:
                for entry in entries:
                    entry.attrib.setdefault(_XML_LANG, inherited_language)
            return entries
        channel = next(child for child in root if _local_name(child) == "channel")
        return [child for child in channel if _local_name(child) == "item"]

    def _to_source_item(
        self,
        entry: Element,
        retrieved_at: datetime,
        request: ConnectorDiscoveryRequest,
    ) -> SourceItem | None:
        is_atom = _local_name(entry) == "entry"
        external_id = _child_text(entry, "id" if is_atom else "guid")
        title = _visible_text(_child_text(entry, "title"))
        body_source = (
            _child_text(entry, "summary", "content")
            if is_atom
            else _child_text(entry, "description", "encoded")
        )
        body = _visible_text(body_source)
        author = self._author(entry, is_atom)
        item_url = self._link(entry, is_atom)
        if item_url is None and _is_http_url(external_id):
            item_url = external_id
        if not external_id and not item_url:
            return None

        try:
            identity = SourceIdentity(
                source_id=self._source_id,
                external_item_id=external_id,
                canonical_url=item_url,
            )
        except InvalidValueObject:
            return None

        published_text = _child_text(entry, "published", "pubdate", "date")
        updated_text = _child_text(entry, "updated")
        if not is_atom:
            published_text = _child_text(entry, "pubdate", "published", "date")
        published_at = _parse_datetime(published_text)
        updated_at = _parse_datetime(updated_text)
        language = self._language(entry)
        missing: set[str] = set()
        limitations: list[str] = []
        for field, value in (
            ("title", title),
            ("description", body),
            ("publication_url", item_url),
        ):
            if value is None:
                missing.add(field)
        if body_source and body is None:
            limitations.append("description_not_extractable_as_visible_text")

        fingerprint_payload = {
            "title": title,
            "body": body,
            "author": author,
            "published_at": published_at.isoformat() if published_at else None,
            "updated_at": updated_at.isoformat() if updated_at else None,
        }
        fingerprint = hashlib.sha256(
            json.dumps(
                fingerprint_payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        ).hexdigest()
        provenance = SourceProvenance(
            source_id=self._source_id,
            connector_id=self.connector_id,
            original_url=self._feed_url,
            retrieved_at=retrieved_at,
            query_id=request.query_id,
            job_id=request.job_id,
        )
        return SourceItem.create(
            identity=identity,
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=body[:500] if body else None,
            normalized_text=body[:_MAX_NORMALIZED_TEXT] if body else None,
            author_label=author,
            content_type=self._content_type,
            language=language,
            published_at=published_at,
            source_updated_at=updated_at,
            completeness=CompletenessAssessment(
                missing_fields=frozenset(missing),
                is_truncated=bool(body and len(body) > _MAX_NORMALIZED_TEXT),
                limitations=tuple(limitations),
            ),
        )

    @staticmethod
    def _author(entry: Element, is_atom: bool) -> str | None:
        if is_atom:
            author = next((child for child in entry if _local_name(child) == "author"), None)
            if author is not None:
                return _visible_text(_child_text(author, "name", "email"))
            return None
        return _visible_text(_child_text(entry, "author", "creator"))

    @staticmethod
    def _link(entry: Element, is_atom: bool) -> str | None:
        if not is_atom:
            value = _child_text(entry, "link")
            if value is None or not _is_http_url(value):
                return None
            try:
                return canonicalize_http_url(value)
            except InvalidValueObject:
                return None
        links = [child for child in entry if _local_name(child) == "link"]
        selected = next(
            (
                child
                for child in links
                if child.attrib.get("rel", "alternate").lower() == "alternate"
                and _is_http_url(child.attrib.get("href"))
            ),
            None,
        )
        value = selected.attrib.get("href") if selected is not None else None
        if not value:
            return None
        try:
            return canonicalize_http_url(value)
        except InvalidValueObject:
            return None

    @staticmethod
    def _language(entry: Element) -> LanguageCode | None:
        value = entry.attrib.get(_XML_LANG)
        if value is None:
            value = _child_text(entry, "language")
        if value is None:
            return None
        try:
            return LanguageCode(value)
        except InvalidValueObject:
            return None

    @staticmethod
    def validate_feed_url(value: str, allow_insecure_http: bool = False) -> str:
        """Validate and canonicalize a feed URL before any client is constructed."""
        try:
            parts = urlsplit(value.strip())
            host = parts.hostname
            _ = parts.port
        except ValueError as error:
            raise ValueError("Feed endpoint URL is malformed.") from error
        allowed_schemes = {"https", "http"} if allow_insecure_http else {"https"}
        if (
            parts.scheme.lower() not in allowed_schemes
            or not host
            or parts.username is not None
            or parts.password is not None
            or parts.fragment
            or host.lower() in {"localhost", "localhost.localdomain"}
        ):
            raise ValueError("Feed endpoint must be an absolute trusted HTTPS URL.")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise ValueError("Feed endpoint must not use a private or reserved IP address.")
        return canonicalize_http_url(value)


__all__ = ["RssFeedConnector"]
