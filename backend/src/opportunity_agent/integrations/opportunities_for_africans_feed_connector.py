"""Metadata-only WordPress RSS adapter for Opportunities for Africans."""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
    ConnectorDiscoveryResult,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId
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
from opportunity_agent.integrations.rss_feed_connector import (
    RssFeedConnector,
    _child_text,
    _parse_datetime,
    _visible_text,
)

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

_FEED_URL = "https://www.opportunitiesforafricans.com/feed/"
_ALLOWED_HOSTS = frozenset({"www.opportunitiesforafricans.com", "opportunitiesforafricans.com"})
_PAGE_SIZE = 10  # Verified against the live WordPress RSS endpoint on 31 Dec 2026.
_MAX_RESULTS = 100
_ATTRIBUTION = (
    "Source : Opportunities for Africans. Cette fiche est une piste de découverte ; "
    "vérifiez les conditions et la candidature auprès de l'organisateur officiel."
)
_SPACE = re.compile(r"\s+")
_OFA_CATEGORIES = frozenset(
    {
        "scholarships",
        "call for applications",
        "fellowships",
        "internships",
        "contests",
        "trainings and conferences",
        "jobs",
        "grants",
        "volunteering",
    }
)


def _text(value: str | None, maximum: int = 500) -> str | None:
    if value is None:
        return None
    normalized = _SPACE.sub(" ", value).strip()
    return normalized[:maximum] or None


def _page_url(base_url: str, page: int) -> str:
    parts = urlsplit(base_url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    if page > 1:
        query["paged"] = str(page)
    else:
        query.pop("paged", None)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))


class OpportunitiesForAfricansFeedConnector(RssFeedConnector):
    """Read bounded WordPress RSS pages and persist only factual publication metadata.

    RSS descriptions are parsed by neither the persistence model nor the extractor:
    they are deliberately discarded. The stored record contains the post title,
    primary taxonomy category, publication timestamp, permalink, post identifier,
    and a source attribution notice only.
    """

    connector_id = "opportunities-for-africans-rss-v1"

    def __init__(
        self,
        *,
        source_id: EntityId,
        max_results_per_discovery: int = 25,
        request_timeout_seconds: float = 12.0,
        max_feed_bytes: int = 2 * 1024 * 1024,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not 1 <= max_results_per_discovery <= _MAX_RESULTS:
            raise ValueError("OFA discovery limit must be between 1 and 100.")
        self._max_results = max_results_per_discovery
        super().__init__(
            source_id=source_id,
            feed_url=_FEED_URL,
            content_type="application/rss+xml",
            request_timeout_seconds=request_timeout_seconds,
            max_feed_bytes=max_feed_bytes,
            http_client=http_client,
        )

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        """Read enough sequential RSS pages to satisfy the bounded request."""
        limit = min(request.limit, self._max_results)
        page_count = max(1, math.ceil(limit / _PAGE_SIZE))
        base_url = self._feed_url
        items: list[SourceItem] = []
        seen: set[tuple[str | None, str | None]] = set()
        bytes_received = 0
        retrieved_at: datetime | None = None
        media_type = self.content_type
        try:
            for page in range(1, page_count + 1):
                self._feed_url = _page_url(base_url, page)
                remaining = limit - len(items)
                page_request = ConnectorDiscoveryRequest(
                    query_id=request.query_id,
                    job_id=request.job_id,
                    limit=remaining,
                    keyword=request.keyword,
                    start_record_num=request.start_record_num,
                    previous_page_fingerprint=request.previous_page_fingerprint,
                    cursor_token=request.cursor_token,
                    cursor_scope_id=request.cursor_scope_id,
                )
                result = await super().discover(page_request)
                bytes_received += result.bytes_received
                retrieved_at = result.retrieved_at
                media_type = result.content_type
                for item in result.items:
                    key = (item.identity.external_item_id, item.identity.canonical_url)
                    if key in seen:
                        continue
                    seen.add(key)
                    items.append(item)
                    if len(items) >= limit:
                        break
                if len(items) >= limit or not result.items:
                    break
        finally:
            self._feed_url = base_url

        if retrieved_at is None:
            # A page is always fetched for a valid request; this is an invariant guard.
            raise RuntimeError("OFA RSS discovery did not retrieve a feed page.")
        return ConnectorDiscoveryResult(
            source_id=self.source_id,
            retrieved_at=retrieved_at,
            content_type=media_type,
            bytes_received=bytes_received,
            items=tuple(items),
        )

    def _to_source_item(
        self,
        entry: Element,
        retrieved_at: datetime,
        request: ConnectorDiscoveryRequest,
    ) -> SourceItem | None:
        """Normalize title, permalink, date and the first WordPress category only."""
        external_id = _text(_child_text(entry, "guid"), 500)
        title = _text(_visible_text(_child_text(entry, "title")), 500)
        article_url = RssFeedConnector._link(entry, False)
        if article_url is None and external_id is not None:
            article_url = external_id if external_id.startswith("https://") else None
        if not title or not article_url:
            return None
        try:
            parsed_url = urlsplit(article_url)
            host = (parsed_url.hostname or "").lower()
            if parsed_url.scheme.lower() != "https" or host not in _ALLOWED_HOSTS:
                return None
            article_url = canonicalize_http_url(article_url)
        except InvalidValueObject, ValueError:
            return None

        published_text = _child_text(entry, "pubdate", "published", "date")
        published_at = _parse_datetime(published_text)
        categories: list[str] = []
        for child in entry:
            if child.tag.rsplit("}", 1)[-1].lower() != "category":
                continue
            label = _text(_visible_text("".join(child.itertext())), 120)
            if label:
                categories.append(label)
        primary_category = next(
            (category for category in categories if category.casefold() in _OFA_CATEGORIES),
            categories[0] if categories else None,
        )

        post_id: str | None = None
        if external_id is not None:
            match = re.search(r"(?:\?|&)p=(\d+)(?:&|$)", external_id)
            post_id = match.group(1) if match else None
            if post_id is None and not external_id.startswith(("http://", "https://")):
                post_id = external_id[:120]
        metadata = {
            "provider": "Opportunities for Africans",
            "source_kind": "publisher_rss_metadata",
            "source_post_id": post_id,
            "publisher_article_url": article_url,
            "primary_category": primary_category,
            "source_category": primary_category,
            "required_attribution": _ATTRIBUTION,
            "data_limitations": [
                (
                    "Seuls le titre, l'identifiant, la catégorie principale, la date et le lien "
                    "sont conservés."
                ),
                (
                    "Les descriptions, extraits, textes intégraux, images et logos ne sont pas "
                    "conservés."
                ),
                "La date de publication OFA n'est pas une date limite de candidature.",
                (
                    "OFA est un diffuseur secondaire ; l'organisateur officiel doit confirmer "
                    "les conditions."
                ),
            ],
        }
        fingerprint_payload = {
            "title": title,
            "post_id": post_id,
            "article_url": article_url,
            "primary_category": primary_category,
            "published_at": published_at.isoformat() if published_at else None,
        }
        fingerprint = hashlib.sha256(
            json.dumps(
                fingerprint_payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        provenance = SourceProvenance(
            source_id=self.source_id,
            connector_id=self.connector_id,
            original_url=self._feed_url,
            retrieved_at=retrieved_at,
            query_id=request.query_id,
            job_id=request.job_id,
        )
        return SourceItem.create(
            identity=SourceIdentity(
                source_id=self.source_id,
                external_item_id=external_id,
                canonical_url=article_url,
            ),
            provenance=provenance,
            content_fingerprint=fingerprint,
            title=title,
            snippet=json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
            normalized_text=None,
            author_label="Opportunities for Africans",
            content_type=self.content_type,
            published_at=published_at,
            completeness=CompletenessAssessment(
                missing_fields=frozenset(
                    field
                    for field, value in (
                        ("source_post_id", post_id),
                        ("primary_category", primary_category),
                        ("publication_date", published_at),
                    )
                    if value is None
                ),
                limitations=(
                    "ofa_metadata_only_no_description_or_media",
                    "secondary_publisher_requires_official_program_verification",
                    "rss_publication_date_is_not_application_deadline",
                ),
            ),
        )


__all__ = ["OpportunitiesForAfricansFeedConnector"]
