"""Application-owned port and DTO for bounded public opportunity-page inspection."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from urllib.parse import urlsplit


@dataclass(frozen=True, slots=True)
class OfficialPageSnapshot:
    """Bounded HTML observation returned by a page-fetch infrastructure adapter."""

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
        """Return whether a safe HTTP(S) destination has this page's exact host."""
        try:
            parts = urlsplit(destination_url)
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
        if address is not None and not address.is_global:
            return False
        try:
            page_host = urlsplit(self.final_url).hostname
        except ValueError:
            return False
        if page_host is None:
            return False
        return page_host.casefold().rstrip(".") == normalized_host


class OfficialOpportunityPageFetcherPort(Protocol):
    """Infrastructure contract for a bounded, read-only public HTML page fetcher."""

    async def fetch(self, url: str) -> OfficialPageSnapshot:
        """Fetch one URL and return a bounded observation without following redirects."""
        ...

    async def aclose(self) -> None:
        """Release the adapter's resources when the inspection has completed."""
        ...


__all__ = ["OfficialOpportunityPageFetcherPort", "OfficialPageSnapshot"]
