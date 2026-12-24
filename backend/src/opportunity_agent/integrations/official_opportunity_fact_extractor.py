"""Conservative extraction and comparison of facts on an inspected provider page.

A field match is only a fact-level comparison. It never certifies organizer ownership,
applicant eligibility, funding availability, or the opportunity as a whole.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from opportunity_agent.domain.assertions import AssertionStatus, FieldAssertionAssessment
from opportunity_agent.domain.assertions.entities.extracted_assertion import AssertionValue
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    canonicalize_http_url,
)
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
    OfficialPageSnapshot,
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


def _normalize_for_comparison(value: str) -> str:
    return " ".join(
        "".join(character if character.isalnum() else " " for character in value.casefold()).split()
    )


@dataclass(frozen=True, slots=True)
class OfficialPageFact:
    """One explicit value and its verbatim page-local evidence."""

    field_path: str
    value: str | date
    quote: str
    source_url: str
    observed_at: datetime
    locator: str

    def __post_init__(self) -> None:
        if self.field_path not in _FIELD_PATHS:
            raise InvalidValueObject("Unsupported official-page fact field path.")
        if type(self.value) is str and not self.value.strip():
            raise InvalidValueObject("Official-page fact value must not be blank.")
        if type(self.value) not in {str, date}:
            raise InvalidValueObject("Official-page facts must be text or calendar dates.")
        if not self.quote.strip() or not self.locator.strip():
            raise InvalidValueObject(
                "Official-page fact evidence must include a quote and locator."
            )
        normalized_url = OfficialOpportunityPageFetcher.validate_url(self.source_url)
        object.__setattr__(self, "source_url", normalized_url)
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise InvalidValueObject("Official-page fact timestamp must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class OfficialPageFactAssessment:
    """Field-level outcome from one provider-page snapshot."""

    field_path: str
    status: AssertionStatus
    facts: tuple[OfficialPageFact, ...] = ()
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.field_path not in _FIELD_PATHS:
            raise InvalidValueObject("Unsupported official-page assessment field path.")
        if type(self.status) is not AssertionStatus or self.status not in {
            AssertionStatus.EXPLICIT,
            AssertionStatus.MISSING,
            AssertionStatus.CONFLICTING,
        }:
            raise InvalidValueObject("Unsupported official-page assessment status.")
        facts = tuple(self.facts)
        if any(type(fact) is not OfficialPageFact for fact in facts):
            raise InvalidValueObject(
                "Official-page assessments must contain OfficialPageFact values."
            )
        if any(fact.field_path != self.field_path for fact in facts):
            raise InvalidValueObject("Official-page fact field path does not match its assessment.")
        values = {fact.value for fact in facts}
        if self.status is AssertionStatus.MISSING:
            if facts or not self.reason:
                raise InvalidValueObject("Missing official-page assessments require a reason only.")
        elif self.status is AssertionStatus.EXPLICIT:
            if not facts or len(values) != 1:
                raise InvalidValueObject(
                    "Explicit official-page assessments require one distinct value."
                )
        elif len(values) < 2:
            raise InvalidValueObject(
                "Conflicting official-page assessments require distinct values."
            )
        object.__setattr__(self, "facts", facts)
        if self.reason is not None:
            object.__setattr__(self, "reason", self.reason.strip() or None)

    @property
    def value(self) -> str | date | None:
        """Return the value only when this page explicitly supports one distinct value."""
        if self.status is not AssertionStatus.EXPLICIT:
            return None
        return self.facts[0].value


class OfficialFactComparisonStatus(StrEnum):
    """Describe comparison strength without making a whole-opportunity decision."""

    MATCH = "match"
    CONFLICT = "conflict"
    REVIEW_REQUIRED = "review_required"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class OfficialPageFactComparison:
    """One field comparison; this is never a global verification flag."""

    field_path: str
    status: OfficialFactComparisonStatus
    rss_value: AssertionValue | None
    official_value: str | date | None
    reason: str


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
        if canonicalize_http_url(requested_url) != canonicalize_http_url(source_url):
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


def compare_official_page_facts(
    rss_assessments: tuple[FieldAssertionAssessment, ...] | list[FieldAssertionAssessment],
    official_assessments: tuple[OfficialPageFactAssessment, ...] | list[OfficialPageFactAssessment],
) -> tuple[OfficialPageFactComparison, ...]:
    """Compare overlapping facts conservatively; never infer eligibility or verification."""
    rss_by_path = _unique_assessments(rss_assessments, "RSS")
    official_by_path = _unique_assessments(official_assessments, "official-page")
    results: list[OfficialPageFactComparison] = []
    for field_path in sorted(set(rss_by_path) | set(official_by_path)):
        rss = rss_by_path.get(field_path)
        official = official_by_path.get(field_path)
        if rss is None or official is None:
            results.append(
                OfficialPageFactComparison(
                    field_path,
                    OfficialFactComparisonStatus.UNAVAILABLE,
                    rss.value if rss is not None else None,
                    official.value if official is not None else None,
                    "one_source_does_not_expose_this_field",
                )
            )
            continue
        if (
            rss.status is AssertionStatus.CONFLICTING
            or official.status is AssertionStatus.CONFLICTING
            or rss.status is AssertionStatus.INFERRED
        ):
            status = OfficialFactComparisonStatus.REVIEW_REQUIRED
            reason = "one_source_contains_conflicting_or_non_explicit_values"
        elif rss.status is AssertionStatus.MISSING or official.status is AssertionStatus.MISSING:
            status = OfficialFactComparisonStatus.UNAVAILABLE
            reason = "one_source_has_no_explicit_value"
        else:
            rss_value = rss.value
            official_value = official.value
            equal = _values_match(field_path, rss_value, official_value)
            if equal:
                status = OfficialFactComparisonStatus.MATCH
                reason = "normalized_explicit_values_match"
            elif field_path == "application.deadline":
                status = OfficialFactComparisonStatus.CONFLICT
                reason = "explicit_application_deadlines_differ"
            else:
                status = OfficialFactComparisonStatus.REVIEW_REQUIRED
                reason = "explicit_values_differ_and_require_human_review"
        results.append(
            OfficialPageFactComparison(
                field_path=field_path,
                status=status,
                rss_value=rss.value,
                official_value=official.value,
                reason=reason,
            )
        )
    return tuple(results)


def _unique_assessments[AssessmentT: (FieldAssertionAssessment, OfficialPageFactAssessment)](
    items: Sequence[AssessmentT], source_name: str
) -> dict[str, AssessmentT]:
    result: dict[str, AssessmentT] = {}
    for item in items:
        field_path = item.field_path
        if field_path in result:
            raise ValueError(f"Duplicate {source_name} assessment for field {field_path}.")
        result[field_path] = item
    return result


def _values_match(
    field_path: str,
    rss_value: AssertionValue | None,
    official_value: str | date | None,
) -> bool:
    if rss_value is None or official_value is None:
        return False
    if type(rss_value) is date or type(official_value) is date:
        return (
            type(rss_value) is date and type(official_value) is date and rss_value == official_value
        )
    if type(rss_value) is not str or type(official_value) is not str:
        return False
    if field_path == "application.url":
        try:
            return canonicalize_http_url(rss_value) == canonicalize_http_url(official_value)
        except InvalidValueObject:
            return False
    return _normalize_for_comparison(rss_value) == _normalize_for_comparison(official_value)
