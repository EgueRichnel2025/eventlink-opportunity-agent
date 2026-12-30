"""Provider-neutral contracts for bounded, non-persistent Web search."""

import ipaddress
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit, urlunsplit

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class WebSearchRequest:
    """A bounded Web query prepared by the application's search planner."""

    query: str
    max_results: int = 10
    topic: str = "general"

    def __post_init__(self) -> None:
        query = self.query.strip()
        if not query or len(query) > 500:
            raise ValueError("Web search query must contain between 1 and 500 characters.")
        if type(self.max_results) is not int or not 1 <= self.max_results <= 20:
            raise ValueError("Web search result limit must be between 1 and 20.")
        if self.topic not in {"general", "news"}:
            raise ValueError("Web search topic must be 'general' or 'news'.")
        object.__setattr__(self, "query", query)


@dataclass(frozen=True, slots=True)
class WebSearchHit:
    """One unverified search lead; it is not an approved opportunity assertion."""

    title: str
    url: str
    content: str
    score: float | None = None
    published_date: str | None = None

    def __post_init__(self) -> None:
        title = self.title.strip()
        content = self.content.strip()
        if not title or len(title) > 1000:
            raise ValueError("Search result title must contain between 1 and 1000 characters.")
        if len(content) > 4000:
            raise ValueError("Search result excerpt cannot exceed 4000 characters.")
        parsed = urlsplit(self.url.strip())
        hostname = parsed.hostname
        if (
            parsed.scheme not in {"http", "https"}
            or hostname is None
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port not in {None, 80, 443}
        ):
            raise ValueError("Search result URL must be a public HTTP(S) URL without credentials.")
        normalized_host = hostname.lower().rstrip(".")
        if normalized_host in {"localhost", "localhost.localdomain"} or normalized_host.endswith(
            (".localhost", ".local", ".internal")
        ):
            raise ValueError("Search result URL cannot target a local hostname.")
        try:
            address = ipaddress.ip_address(normalized_host)
        except ValueError:
            address = None
        if address is not None and (
            not address.is_global or address.is_multicast or address.is_unspecified
        ):
            raise ValueError("Search result URL cannot target a non-public IP address.")
        if self.score is not None and (
            isinstance(self.score, bool) or not 0 <= float(self.score) <= 1
        ):
            raise ValueError("Search result score must be between 0 and 1.")
        if self.published_date is not None and len(self.published_date) > 80:
            raise ValueError("Search result publication date is too long.")
        normalized_url = urlunsplit(
            (parsed.scheme.lower(), parsed.netloc.lower(), parsed.path or "/", parsed.query, "")
        )
        object.__setattr__(self, "title", title)
        object.__setattr__(self, "url", normalized_url)
        object.__setattr__(self, "content", content)
        if self.score is not None:
            object.__setattr__(self, "score", float(self.score))


@dataclass(frozen=True, slots=True)
class WebSearchResponse:
    """Transient search results with provenance and no implicit persistence."""

    source_id: EntityId
    provider_id: str
    query: str
    retrieved_at: datetime
    results: tuple[WebSearchHit, ...]
    credits_used: int | None = None

    def __post_init__(self) -> None:
        if self.retrieved_at.tzinfo is None or self.retrieved_at.utcoffset() is None:
            raise ValueError("Web search retrieval timestamp must be timezone-aware.")
        if not self.provider_id.strip() or len(self.provider_id) > 100:
            raise ValueError("Web search provider identifier is invalid.")
        if self.credits_used is not None and (
            type(self.credits_used) is not int or self.credits_used < 0
        ):
            raise ValueError("Web search credit count must be a non-negative integer.")


__all__ = ["WebSearchHit", "WebSearchRequest", "WebSearchResponse"]
