"""Conservative extraction of explicitly labelled opportunity facts from RSS items."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from decimal import Decimal
from urllib.parse import urlsplit

from opportunity_agent.domain.assertions import (
    AssertionStatus,
    Evidence,
    EvidenceLocator,
    EvidenceLocatorKind,
    ExtractedAssertion,
    FieldAssertionAssessment,
)
from opportunity_agent.domain.assertions.entities.extracted_assertion import AssertionValue
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    canonicalize_http_url,
)

_CONNECTOR_IDS = frozenset(
    {
        "rss-atom-feed-v1",
        "jubajobs-jobs-rss-v1",
        "jubajobs-tenders-rss-v1",
        "jubajobs-opportunities-rss-v1",
    }
)
_JUBAJOBS_CATEGORY = re.compile(r"(?:^|\s)JubaJobs category:\s*(.{1,120})$", re.IGNORECASE)
_ANALYZER_VERSION = "rss-labelled-metadata-v1"
_PROMPT_VERSION = "not_applicable_deterministic_extractor"
_SCHEMA_VERSION = "rss-opportunity-assertions-v1"
_CONFIDENCE = Decimal("1")
_SPACE = re.compile(r"\s+")
_ORGANIZER_PATTERNS = (
    re.compile(r"\b(?:organizer|organiser)\s*[:\-]\s*([^.;\n]{2,120})", re.IGNORECASE),
    re.compile(r"\b(?:organized|organised|hosted)\s+by\s+([^.;\n]{2,120})", re.IGNORECASE),
)
_ELIGIBILITY_PATTERN = re.compile(
    r"\b(?:eligibility|eligible applicants?|who can apply)\s*[:\-]\s*"
    r"(.{10,400}?)(?:[.!?](?:\s|$)|$)",
    re.IGNORECASE,
)
_DEADLINE_LABEL = re.compile(
    r"\b(?:application\s+deadline|deadline|applications?\s+close(?:s)?|"
    r"close(?:s)?|apply\s+by)\b\s*[:\-]?\s*([^\n]{1,90})",
    re.IGNORECASE,
)
_DATE_TOKEN = re.compile(
    r"\b(?:"
    r"\d{4}-\d{2}-\d{2}|"
    r"\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|"
    r"October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
    r"\s+\d{4}|"
    r"(?:January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
    r"\s+\d{1,2},?\s+\d{4})\b",
    re.IGNORECASE,
)
_APPLICATION_URL = re.compile(
    r"\b(?:official\s+)?(?:application|apply)(?:\s+(?:here|link|url))?\s*[:\-]\s*"
    r"(https?://[^\s<>\"')\]]+)",
    re.IGNORECASE,
)


def _text(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = _SPACE.sub(" ", value).strip()
    return normalized or None


def _parse_explicit_date(value: str) -> date | None:
    normalized = value.strip()
    for pattern in (
        "%Y-%m-%d",
        "%d %B %Y",
        "%d %b %Y",
        "%B %d, %Y",
        "%B %d %Y",
        "%b %d, %Y",
        "%b %d %Y",
    ):
        try:
            return datetime.strptime(normalized, pattern).date()
        except ValueError:
            continue
    return None


def _application_url(source_item: SourceItem, text: str) -> tuple[str, str] | None:
    match = _APPLICATION_URL.search(text)
    if match is None:
        return None
    raw_url = match.group(1).rstrip(".,;:!?]")
    try:
        normalized_url = canonicalize_http_url(raw_url)
        application_host = urlsplit(normalized_url).hostname
        article_host = (
            urlsplit(source_item.identity.canonical_url).hostname
            if source_item.identity.canonical_url is not None
            else None
        )
    except InvalidValueObject, ValueError:
        return None
    if application_host is None or application_host == article_host:
        return None
    return normalized_url, raw_url


class RssOpportunityMetadataExtractor:
    """Extract only labelled facts visible in one immutable RSS/Atom source version.

    The feed publisher's author label is deliberately not treated as the opportunity
    organizer. Unlabelled dates and URLs are not interpreted as deadlines or official
    application links. Every extracted value carries the exact text quote that supports it.
    """

    analyzer_version = _ANALYZER_VERSION
    prompt_version = _PROMPT_VERSION
    schema_version = _SCHEMA_VERSION
    trusted_identity_field_paths = frozenset()

    def extract(
        self,
        source_item: SourceItem,
        *,
        extracted_at: datetime | None = None,
    ) -> tuple[FieldAssertionAssessment, ...]:
        """Return explicit source assertions and missing assessments for supported fields."""
        if source_item.provenance.connector_id not in _CONNECTOR_IDS:
            raise InvalidValueObject(
                "RSS opportunity extraction requires an RSS/Atom source item "
                "or a supported JubaJobs RSS item."
            )

        at = extracted_at or datetime.now(UTC)
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("Assertion extraction timestamp must be timezone-aware.")

        raw_description = _text(source_item.normalized_text or source_item.snippet)
        category_match = _JUBAJOBS_CATEGORY.search(raw_description or "")
        category = _text(category_match.group(1)) if category_match else None
        description = (
            _text((raw_description or "")[: category_match.start()])
            if category_match is not None
            else raw_description
        )
        assessments: list[FieldAssertionAssessment] = []
        self._append(
            assessments,
            source_item,
            "opportunity.title",
            source_item.title,
            locator=EvidenceLocator(kind=EvidenceLocatorKind.STRUCTURED_FIELD, locator="title"),
            at=at,
            missing_reason="source_title_unavailable",
        )
        self._append(
            assessments,
            source_item,
            "opportunity.category",
            category,
            locator=(
                EvidenceLocator(
                    kind=EvidenceLocatorKind.TEXT_QUOTE,
                    locator="normalized_text",
                    quote=category_match.group(0).strip(),
                )
                if category_match is not None and category is not None
                else None
            ),
            at=at,
            missing_reason="feed_category_unavailable",
        )
        self._append(
            assessments,
            source_item,
            "opportunity.description",
            description,
            locator=(
                EvidenceLocator(
                    kind=EvidenceLocatorKind.TEXT_QUOTE,
                    locator="normalized_text",
                    quote=description,
                )
                if description is not None
                else None
            ),
            at=at,
            missing_reason="feed_description_unavailable",
        )

        organizer_match = next(
            (
                match
                for pattern in _ORGANIZER_PATTERNS
                if (match := pattern.search(description or "")) is not None
            ),
            None,
        )
        organizer = _text(organizer_match.group(1)) if organizer_match else None
        self._append_from_match(
            assessments,
            source_item,
            "opportunity.organizer",
            organizer,
            organizer_match,
            at=at,
            missing_reason="not_explicitly_stated_in_feed_item",
        )

        eligibility_match = _ELIGIBILITY_PATTERN.search(description or "")
        eligibility = _text(eligibility_match.group(1)) if eligibility_match else None
        self._append_from_match(
            assessments,
            source_item,
            "eligibility.description",
            eligibility,
            eligibility_match,
            at=at,
            missing_reason="not_explicitly_stated_in_feed_item",
        )

        deadline_label = _DEADLINE_LABEL.search(description or "")
        deadline_token = _DATE_TOKEN.search(deadline_label.group(1)) if deadline_label else None
        deadline = (
            _parse_explicit_date(deadline_token.group(0)) if deadline_token is not None else None
        )
        self._append_from_match(
            assessments,
            source_item,
            "application.deadline",
            deadline,
            deadline_token,
            at=at,
            missing_reason=(
                "provider_date_unparseable"
                if deadline_label is not None
                else "not_explicitly_stated_in_feed_item"
            ),
        )

        application_link = _application_url(source_item, description or "")
        self._append(
            assessments,
            source_item,
            "application.url",
            application_link[0] if application_link else None,
            locator=(
                EvidenceLocator(
                    kind=EvidenceLocatorKind.TEXT_QUOTE,
                    locator="normalized_text",
                    quote=application_link[1],
                )
                if application_link is not None
                else None
            ),
            at=at,
            missing_reason="not_explicitly_stated_in_feed_item",
        )
        return tuple(assessments)

    def _append_from_match(
        self,
        assessments: list[FieldAssertionAssessment],
        source_item: SourceItem,
        field_path: str,
        value: AssertionValue | None,
        match: re.Match[str] | None,
        *,
        at: datetime,
        missing_reason: str,
    ) -> None:
        quote = match.group(0).strip() if match is not None else None
        locator = (
            EvidenceLocator(
                kind=EvidenceLocatorKind.TEXT_QUOTE,
                locator="normalized_text",
                quote=quote,
            )
            if quote is not None
            else None
        )
        self._append(
            assessments,
            source_item,
            field_path,
            value,
            locator=locator,
            at=at,
            missing_reason=missing_reason,
        )

    def _append(
        self,
        assessments: list[FieldAssertionAssessment],
        source_item: SourceItem,
        field_path: str,
        value: AssertionValue | None,
        *,
        locator: EvidenceLocator | None,
        at: datetime,
        missing_reason: str,
    ) -> None:
        if value is None or locator is None:
            assessments.append(
                FieldAssertionAssessment(
                    field_path=field_path,
                    status=AssertionStatus.MISSING,
                    reason=missing_reason,
                )
            )
            return

        evidence = Evidence.capture(
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            locator=locator,
            observed_value=locator.quote or str(value),
            at=at,
        )
        assertion = ExtractedAssertion.create(
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            field_path=field_path,
            value=value,
            status=AssertionStatus.EXPLICIT,
            evidence=(evidence,),
            confidence=_CONFIDENCE,
            analyzer_version=self.analyzer_version,
            prompt_version=self.prompt_version,
            schema_version=self.schema_version,
            extracted_at=at,
        )
        assessments.append(
            FieldAssertionAssessment(
                field_path=field_path,
                status=AssertionStatus.EXPLICIT,
                assertions=(assertion,),
            )
        )


__all__ = ["RssOpportunityMetadataExtractor"]
