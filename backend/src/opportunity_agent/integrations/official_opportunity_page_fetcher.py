"""Bounded, read-only inspection of a candidate opportunity provider page.

This adapter reports page observations only. It does not certify that a page is
owned by a funder, that an application is open, or that extracted facts are true.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit

import httpx

_MAX_RESPONSE_BYTES = 2 * 1024 * 1024
_MAX_VISIBLE_TEXT = 100_000
_MAX_LINKS = 500


@dataclass(frozen=True, slots=True)
class OfficialPageSnapshot:
    """A bounded snapshot of the public HTML returned for one candidate URL."""

    requested_url: str
    final_url: str
    status_code: int
    content_type: str
    fetched_at: datetime
    title: str | None
    description: str | None
    visible_text: str
    links: tuple[tuple[str, str], ...]
    bytes_received: int

    def is_same_host_destination(self, destination_url: str) -> bool:
        """Return whether a safe HTTP(S) destination has this page's exact host.

        This deliberately does not treat subdomains or lookalike suffixes as
        equivalent. A same-host result is only a URL relationship, not proof
        that the page or application endpoint is authentic.
        """
        if not _is_http_url(destination_url):
            return False
        try:
            page_host = urlsplit(self.final_url).hostname
            destination_host = urlsplit(destination_url).hostname
        except ValueError:
            return False
        if page_host is None or destination_host is None:
            return False
        return page_host.casefold().rstrip(".") == destination_host.casefold().rstrip(".")


class _PageParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.hidden_depth = 0
        self.in_title = False
        self.title_parts: list[str] = []
        self.description: str | None = None
        self.text_parts: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.anchor: tuple[str, list[str]] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value for key, value in attrs}
        normalized = tag.lower()
        if normalized in {"script", "style", "noscript", "template", "svg"}:
            self.hidden_depth += 1
            return
        if self.hidden_depth:
            return
        if normalized == "title":
            self.in_title = True
        elif normalized == "meta":
            meta_name = values.get("name")
            content = values.get("content")
            if meta_name is not None and meta_name.lower() == "description" and content:
                self.description = _normalize(content)
        elif normalized == "a" and values.get("href") and len(self.links) < _MAX_LINKS:
            from urllib.parse import urljoin

            self.anchor = (urljoin(self.base_url, values["href"] or ""), [])
        elif normalized in {"p", "br", "div", "li", "h1", "h2", "h3", "section"}:
            self.text_parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        normalized = tag.lower()
        if normalized in {"script", "style", "noscript", "template", "svg"} and self.hidden_depth:
            self.hidden_depth -= 1
            return
        if self.hidden_depth:
            return
        if normalized == "title":
            self.in_title = False
        elif normalized == "a" and self.anchor is not None:
            url, parts = self.anchor
            label = _normalize(" ".join(parts))
            if label and _is_http_url(url):
                self.links.append((label, url))
            self.anchor = None
        elif normalized in {"p", "br", "div", "li", "h1", "h2", "h3", "section"}:
            self.text_parts.append(" ")

    def handle_data(self, data: str) -> None:
        if self.hidden_depth:
            return
        if self.in_title:
            self.title_parts.append(data)
        self.text_parts.append(data)
        if self.anchor is not None:
            self.anchor[1].append(data)


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _normalize_allowed_host(value: str) -> str:
    """Normalize one explicitly configured public DNS hostname."""
    host = value.strip().casefold().rstrip(".")
    if not host or any(character in host for character in "/\\:@?#"):
        raise ValueError("Allowed page hosts must be hostnames without URL components.")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Local hostnames cannot be added to the page allow-list.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("The page allow-list accepts DNS hostnames, not IP literals.")
    try:
        ascii_host = host.encode("idna").decode("ascii")
    except UnicodeError as error:
        raise ValueError("Allowed page hostname is invalid.") from error
    labels = ascii_host.split(".")
    if (
        len(ascii_host) > 253
        or len(labels) < 2
        or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
    ):
        raise ValueError("Allowed page hostname is invalid.")
    return ascii_host


def _is_http_url(value: str) -> bool:
    """Keep only ordinary public HTTP(S) destinations as page-link observations."""
    try:
        parts = urlsplit(value)
        scheme = parts.scheme.lower()
        host = parts.hostname
        port = parts.port
    except ValueError:
        return False

    if scheme not in {"http", "https"} or not host:
        return False
    if parts.username is not None or parts.password is not None:
        return False
    if port is not None and port != (80 if scheme == "http" else 443):
        return False

    normalized_host = host.lower().rstrip(".")
    if normalized_host == "localhost" or normalized_host.endswith(
        (".localhost", ".local", ".internal")
    ):
        return False
    try:
        address = ipaddress.ip_address(normalized_host)
    except ValueError:
        address = None
    return address is None or address.is_global


class OfficialOpportunityPageFetcher:
    """Fetch one HTTPS page with strict limits and no automatic redirects."""

    def __init__(
        self,
        *,
        allowed_hosts: Iterable[str],
        http_client: httpx.AsyncClient | None = None,
        timeout_seconds: float = 10.0,
        max_response_bytes: int = _MAX_RESPONSE_BYTES,
    ) -> None:
        if not 0 < timeout_seconds <= 30:
            raise ValueError("Page fetch timeout must be between 0 and 30 seconds.")
        if not 1024 <= max_response_bytes <= 10 * 1024 * 1024:
            raise ValueError("Page response limit must be between 1 KiB and 10 MiB.")
        if http_client is not None and http_client.follow_redirects:
            raise ValueError("Injected page HTTP clients must disable redirects.")
        self._allowed_hosts = frozenset(_normalize_allowed_host(host) for host in allowed_hosts)
        if not self._allowed_hosts:
            raise ValueError("At least one explicitly approved page host is required.")
        self._max_response_bytes = max_response_bytes
        self._client = http_client or httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=False,
            trust_env=False,
            limits=httpx.Limits(max_connections=2, max_keepalive_connections=1),
            headers={
                "user-agent": "EventLinkOpportunityVerifier/1.0 (+read-only public-page inspection)"
            },
        )
        self._owns_client = http_client is None

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    @staticmethod
    def validate_url(value: str) -> str:
        try:
            parts = urlsplit(value.strip())
            host = parts.hostname
            port = parts.port
        except ValueError as error:
            raise ValueError("Candidate page URL is malformed.") from error
        if parts.scheme.lower() != "https" or not host:
            raise ValueError("Candidate page URL must be an absolute HTTPS URL.")
        if parts.username is not None or parts.password is not None:
            raise ValueError("Candidate page URL must not contain embedded credentials.")
        if port not in {None, 443}:
            raise ValueError("Candidate page URL must use the standard HTTPS port.")
        normalized_host = host.lower().rstrip(".")
        if normalized_host == "localhost" or normalized_host.endswith(
            (".localhost", ".local", ".internal")
        ):
            raise ValueError("Candidate page URL cannot target a local hostname.")
        try:
            address = ipaddress.ip_address(normalized_host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise ValueError("Candidate page URL cannot target a non-public IP address.")
        return value.strip()

    async def fetch(self, url: str) -> OfficialPageSnapshot:
        requested_url = self.validate_url(url)
        requested_host = urlsplit(requested_url).hostname
        if (
            requested_host is None
            or _normalize_allowed_host(requested_host) not in self._allowed_hosts
        ):
            raise ValueError("Candidate page host is outside the exact-host allow-list.")
        try:
            async with self._client.stream(
                "GET", requested_url, headers={"accept": "text/html,application/xhtml+xml"}
            ) as response:
                if 300 <= response.status_code < 400:
                    raise ValueError(
                        "Provider page redirect is not followed; resolve and review it separately."
                    )
                if response.status_code != 200:
                    raise ValueError(f"Provider page returned HTTP {response.status_code}.")
                content_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if content_type not in {"text/html", "application/xhtml+xml"}:
                    raise ValueError("Provider page content type is not HTML.")
                content_length = response.headers.get("content-length")
                if content_length and int(content_length) > self._max_response_bytes:
                    raise ValueError("Provider page exceeds the configured response size limit.")
                chunks: list[bytes] = []
                received = 0
                async for chunk in response.aiter_bytes():
                    received += len(chunk)
                    if received > self._max_response_bytes:
                        raise ValueError(
                            "Provider page exceeds the configured response size limit."
                        )
                    chunks.append(chunk)
                body = b"".join(chunks)
                final_url = str(response.url)
                status_code = response.status_code
        except httpx.HTTPError as error:
            raise ValueError("Provider page request failed.") from error

        # A client with redirects disabled should never change the request URL.
        if final_url != requested_url:
            raise ValueError("Provider page response URL differs from the requested URL.")
        parser = _PageParser(final_url)
        parser.feed(body.decode("utf-8", errors="replace"))
        visible_text = _normalize(" ".join(parser.text_parts))[:_MAX_VISIBLE_TEXT]
        return OfficialPageSnapshot(
            requested_url=requested_url,
            final_url=final_url,
            status_code=status_code,
            content_type=content_type,
            fetched_at=datetime.now(UTC),
            title=_normalize(" ".join(parser.title_parts)) or None,
            description=parser.description,
            visible_text=visible_text,
            links=tuple(parser.links),
            bytes_received=received,
        )
