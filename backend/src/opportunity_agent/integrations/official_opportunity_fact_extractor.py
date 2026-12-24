"""Conservative extraction and comparison of facts on an inspected provider page.

A field match is only a fact-level comparison. It never certifies organizer ownership,
applicant eligibility, funding availability, or the opportunity as a whole.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.official_verification.entities import (
    OfficialPageFact,
    OfficialPageFactAssessment,
    OfficialPageSnapshot,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    canonicalize_http_url,
)
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
)

_ANALYZER_VERSION = "official-provider-labelled-facts-v1"
_FIELD_PATHS = (
    "opportunity.organizer",
    "application.deadline",
    "application.url",
    "eligibility.countries",
    "eligibility.description",
    "opportunity.study_level",
    "funding.description",
)
_SPACE = re.compile(r"\s+")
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
_DEADLINE_LABEL = re.compile(
    r"\b(?:(?:application\s+deadline|deadline)\s*[:\-–]\s*|"
    r"applications?\s+close(?:s)?\s+(?:on\s+)?|apply\s+by\s+)"
    r"(?P<value>[^.!?\n]{1,160})",
    re.IGNORECASE,
)
_ORGANIZER_BY = re.compile(
    r"\b(?:organized|organised|hosted)\s+by\s+(?P<value>[^.!?\n]{2,160})",
    re.IGNORECASE,
)
_LABELS: dict[str, tuple[str, ...]] = {
    "opportunity.organizer": ("organizer", "organiser"),
    "eligibility.countries": (
        "eligible countries",
        "countries eligible",
        "eligible nationalities",
    ),
    "eligibility.description": (
        "eligibility",
        "eligible applicants",
        "who can apply",
    ),
    "opportunity.study_level": (
        "study level",
        "degree level",
        "academic level",
        "education level",
    ),
    "funding.description": (
        "funding",
        "financial support",
        "benefits",
        "award",
        "stipend",
        "scholarship value",
    ),
}
_APPLICATION_LINK_LABEL = re.compile(
    r"\b(?:apply(?:\s+(?:now|here|online|for))?|"
    r"application(?:\s+(?:portal|form|link))?|"
    r"submit\s+(?:an?\s+)?application|"
    r"start\s+(?:an?\s+)?application)\b",
    re.IGNORECASE,
)


def _normalize(value: str) -> str:
    return _SPACE.sub(" ", value).strip()


def _parse_date(value: str) -> date | None:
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


def _labelled_segments(text: str, labels: tuple[str, ...]) -> tuple[tuple[str, str], ...]:
    alternatives = "|".join(re.escape(label) for label in sorted(labels, key=len, reverse=True))
    pattern = re.compile(
        rf"\b(?:{alternatives})\s*[:\-–]\s*(?P<value>[^\n]{{2,500}}?)"
        rf"(?=[.!?](?:\s+[A-Z]|$)|$)",
        re.IGNORECASE,
    )
    results: list[tuple[str, str]] = []
    for match in pattern.finditer(text):
        value = _normalize(match.group("value").rstrip(" ,;:-–"))
        if value:
            results.append((value, _normalize(match.group(0))))
    return tuple(results)


class OfficialOpportunityFactExtractor:
    """Extract explicit organizer, date, eligibility, level, and funding statements."""

    analyzer_version = _ANALYZER_VERSION

    def extract(
        self,
        snapshot: OfficialPageSnapshot,
    ) -> tuple[OfficialPageFactAssessment, ...]:
        """Return explicit facts with exact quotations or a field-level missing reason."""
        if snapshot.status_code != 200:
            raise InvalidValueObject("Official-page fact extraction requires HTTP 200.")
        if snapshot.content_type not in {"text/html", "application/xhtml+xml"}:
            raise InvalidValueObject("Official-page fact extraction requires an HTML snapshot.")
        requested_url = OfficialOpportunityPageFetcher.validate_url(snapshot.requested_url)
        source_url = OfficialOpportunityPageFetcher.validate_url(snapshot.final_url)
        if requested_url != source_url:
            raise InvalidValueObject(
                "Official-page facts require an explicitly reviewed final URL."
            )
        if snapshot.fetched_at.tzinfo is None or snapshot.fetched_at.utcoffset() is None:
            raise InvalidValueObject("Official-page snapshot timestamp must be timezone-aware.")

        text = snapshot.visible_text
        facts_by_path: dict[str, list[OfficialPageFact]] = {path: [] for path in _FIELD_PATHS}

        for value, quote in _labelled_segments(text, _LABELS["opportunity.organizer"]):
            facts_by_path["opportunity.organizer"].append(
                self._fact("opportunity.organizer", value, quote, source_url, snapshot, "body_text")
            )
        for match in _ORGANIZER_BY.finditer(text):
            value = _normalize(match.group("value").rstrip(" ,;:-–"))
            if value:
                facts_by_path["opportunity.organizer"].append(
                    self._fact(
                        "opportunity.organizer",
                        value,
                        _normalize(match.group(0)),
                        source_url,
                        snapshot,
                        "body_text",
                    )
                )

        deadline_labels = tuple(_DEADLINE_LABEL.finditer(text))
        deadline_has_unparseable_statement = False
        for match in deadline_labels:
            quote = _normalize(match.group(0))
            date_matches = tuple(_DATE_TOKEN.finditer(match.group("value")))
            parsed_dates = tuple(
                parsed
                for date_match in date_matches
                if (parsed := _parse_date(date_match.group(0))) is not None
            )
            if not parsed_dates or len(parsed_dates) != len(date_matches):
                deadline_has_unparseable_statement = True
                continue
            for parsed in parsed_dates:
                facts_by_path["application.deadline"].append(
                    self._fact(
                        "application.deadline", parsed, quote, source_url, snapshot, "body_text"
                    )
                )
        if deadline_has_unparseable_statement:
            # A second explicit but unparseable deadline statement prevents a single
            # parseable date from being treated as the complete page-level answer.
            facts_by_path["application.deadline"].clear()

        for field_path in (
            "eligibility.countries",
            "eligibility.description",
            "opportunity.study_level",
            "funding.description",
        ):
            for value, quote in _labelled_segments(text, _LABELS[field_path]):
                facts_by_path[field_path].append(
                    self._fact(field_path, value, quote, source_url, snapshot, "body_text")
                )

        for label, candidate_url in snapshot.links:
            normalized_label = _normalize(label)
            if not _APPLICATION_LINK_LABEL.search(normalized_label):
                continue
            try:
                application_url = OfficialOpportunityPageFetcher.validate_url(candidate_url)
                application_url = canonicalize_http_url(application_url)
            except InvalidValueObject, ValueError:
                continue
            facts_by_path["application.url"].append(
                self._fact(
                    "application.url",
                    application_url,
                    normalized_label,
                    source_url,
                    snapshot,
                    f"anchor:{normalized_label}",
                )
            )

        assessments: list[OfficialPageFactAssessment] = []
        for field_path in _FIELD_PATHS:
            facts = tuple(facts_by_path[field_path])
            unique_facts: dict[str | date, OfficialPageFact] = {}
            for fact in facts:
                unique_facts.setdefault(fact.value, fact)
            distinct = tuple(unique_facts.values())
            if distinct:
                assessments.append(
                    OfficialPageFactAssessment(
                        field_path=field_path,
                        status=(
                            AssertionStatus.CONFLICTING
                            if len(distinct) > 1
                            else AssertionStatus.EXPLICIT
                        ),
                        facts=distinct,
                    )
                )
            else:
                reason = (
                    "provider_date_unparseable"
                    if field_path == "application.deadline"
                    and deadline_labels
                    and deadline_has_unparseable_statement
                    else "not_explicitly_labelled_on_provider_page"
                )
                assessments.append(
                    OfficialPageFactAssessment(
                        field_path=field_path,
                        status=AssertionStatus.MISSING,
                        reason=reason,
                    )
                )
        return tuple(assessments)

    @staticmethod
    def _fact(
        field_path: str,
        value: str | date,
        quote: str,
        source_url: str,
        snapshot: OfficialPageSnapshot,
        locator: str,
    ) -> OfficialPageFact:
        return OfficialPageFact(
            field_path=field_path,
            value=value,
            quote=quote,
            source_url=source_url,
            observed_at=snapshot.fetched_at,
            locator=locator,
        )
