"""A publication identity scoped to one source, never globally by URL alone."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import SplitResult, urlsplit, urlunsplit

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId


def canonicalize_http_url(value: str) -> str:
    raw = value.strip()
    try:
        parts: SplitResult = urlsplit(raw)
        hostname = parts.hostname
        port = parts.port
    except ValueError as error:
        raise InvalidValueObject("Source URL is malformed.") from error
    if parts.scheme.lower() not in {"http", "https"} or not hostname:
        raise InvalidValueObject("Source URL must be an absolute HTTP or HTTPS URL.")
    if parts.username is not None or parts.password is not None:
        raise InvalidValueObject("Source URLs must not contain embedded credentials.")
    host = hostname.lower()
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    default_port = (parts.scheme.lower() == "http" and port == 80) or (
        parts.scheme.lower() == "https" and port == 443
    )
    netloc = host if port is None or default_port else f"{host}:{port}"
    return urlunsplit(
        (parts.scheme.lower(), netloc, parts.path or "/", parts.query, parts.fragment)
    )


@dataclass(frozen=True, slots=True)
class SourceIdentity:
    """Identity evidence for one publication within a specific source."""

    source_id: EntityId
    external_item_id: str | None = None
    canonical_url: str | None = None

    def __post_init__(self) -> None:
        external_id = self.external_item_id.strip() if self.external_item_id else None
        if external_id == "":
            raise InvalidValueObject("External item identifier must not be blank.")
        if self.canonical_url is not None:
            object.__setattr__(self, "canonical_url", canonicalize_http_url(self.canonical_url))
        if external_id is None and self.canonical_url is None:
            raise InvalidValueObject("Source identity requires an external id or canonical URL.")
        object.__setattr__(self, "external_item_id", external_id)

    def identifies_same_publication(self, other: SourceIdentity) -> bool:
        """Compare identity only inside the same source and without guessing continuity."""
        if self.source_id != other.source_id:
            return False
        if self.external_item_id is not None and other.external_item_id is not None:
            return self.external_item_id == other.external_item_id
        return self.canonical_url is not None and self.canonical_url == other.canonical_url
