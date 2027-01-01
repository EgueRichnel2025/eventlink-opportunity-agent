"""Provider-specific, fixed-endpoint RSS connectors for JubaJobs."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.integrations.rss_feed_connector import RssFeedConnector

if TYPE_CHECKING:
    from xml.etree.ElementTree import Element

    from opportunity_agent.application.contracts.connectors.source_connector import (
        ConnectorDiscoveryRequest,
    )
    from opportunity_agent.domain.source_items.entities.source_item import SourceItem

FEED_URLS = {
    "jobs": "https://jubajobs.com/feed/jobs",
    "tenders": "https://jubajobs.com/feed/tenders",
    "opportunities": "https://jubajobs.com/feed/opportunities",
}
CONNECTOR_IDS = {
    "jobs": "jubajobs-jobs-rss-v1",
    "tenders": "jubajobs-tenders-rss-v1",
    "opportunities": "jubajobs-opportunities-rss-v1",
}
_ALLOWED_LISTING_HOSTS = frozenset({"jubajobs.com", "www.jubajobs.com"})
_ATTRIBUTION = (
    "Source : JubaJobs. Cette annonce provient du flux partenaire JubaJobs ; "
    "consultez la fiche JubaJobs pour les détails et la candidature."
)
_CLOSE_DATE = re.compile(r"\bCloses\s+(\d{4}-\d{2}-\d{2})\b", re.IGNORECASE)


class JubaJobsFeedConnector(RssFeedConnector):
    """Read one of JubaJobs' three partner feeds; never follow external URLs."""

    supports_keyword_discovery = False

    def __init__(
        self,
        *,
        source_id: EntityId,
        feed_type: str,
        request_timeout_seconds: float = 12.0,
        max_feed_bytes: int = 2 * 1024 * 1024,
        http_client=None,
    ) -> None:
        if feed_type not in FEED_URLS:
            raise ValueError("Unsupported JubaJobs feed type.")
        self.feed_type = feed_type
        super().__init__(
            source_id=source_id,
            feed_url=FEED_URLS[feed_type],
            content_type="application/rss+xml",
            request_timeout_seconds=request_timeout_seconds,
            max_feed_bytes=max_feed_bytes,
            http_client=http_client,
        )

    @property
    def connector_id(self) -> str:
        return CONNECTOR_IDS[self.feed_type]

    def _to_source_item(
        self,
        entry: Element,
        retrieved_at,
        request: ConnectorDiscoveryRequest,
    ) -> SourceItem | None:
        item = super()._to_source_item(entry, retrieved_at, request)
        if item is None:
            return None
        listing_url = item.identity.canonical_url
        if listing_url is None:
            return None
        listing_parts = urlsplit(listing_url)
        if (
            listing_parts.hostname not in _ALLOWED_LISTING_HOSTS
            or not listing_parts.path.startswith("/listings/")
        ):
            return None

        category = None
        for child in entry:
            if child.tag.rsplit("}", 1)[-1].lower() == "category":
                category = " ".join("".join(child.itertext()).split())
                if category:
                    break
        marker = f"JubaJobs category: {category}" if category else None
        normalized_text = " ".join(part for part in (item.normalized_text, marker) if part)
        description = item.normalized_text or item.snippet or ""
        parts = [part.strip() for part in description.split("·")]
        employer = None
        location = None
        if self.feed_type in {"jobs", "tenders"}:
            employer = parts[0] if parts and parts[0] else None
            location = parts[1] if len(parts) > 1 and parts[1] else None
        else:
            location = (
                parts[0]
                if parts
                and (
                    "," in parts[0]
                    or parts[0].casefold() in {"online", "remote", "virtual", "global", "worldwide"}
                )
                else None
            )
        closing_match = _CLOSE_DATE.search(description)
        close_date = closing_match.group(1) if closing_match else None
        collection = {
            "jobs": "jobs",
            "tenders": "tenders",
            "opportunities": "opportunities",
        }[self.feed_type]
        metadata = {
            "provider": "JubaJobs",
            "source_kind": "provider_partner_rss",
            "source_feed_type": self.feed_type,
            "collection": collection,
            "source_category": category,
            "provider_listing_url": listing_url,
            "required_attribution": _ATTRIBUTION,
            "attribution": _ATTRIBUTION,
            "location": location,
            "employer": employer if self.feed_type == "jobs" else None,
            "contracting_authority": employer if self.feed_type == "tenders" else None,
            "close_date": close_date,
            "description_excerpt": (item.snippet or "")[:500] or None,
            "data_limitations": [
                "Annonce relayée par JubaJobs ; EventLink ne vérifie pas les faits publiés.",
                "Éligibilité au Bénin à confirmer auprès de l’organisateur.",
                "Date de clôture copiée du flux, sans vérification indépendante.",
                "Chaque annonce doit conserver son attribution et son lien JubaJobs.",
            ],
        }
        fingerprint = hashlib.sha256(
            json.dumps(
                {"fingerprint": item.content_fingerprint, "metadata": metadata},
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        return replace(
            item,
            snippet=json.dumps(metadata, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
            normalized_text=normalized_text[:50_000],
            author_label=employer,
            content_fingerprint=fingerprint,
        )


__all__ = ["CONNECTOR_IDS", "FEED_URLS", "JubaJobsFeedConnector"]
