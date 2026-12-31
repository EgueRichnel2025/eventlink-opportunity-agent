"""Domain records describing observed provider-page facts and comparisons."""

import ipaddress
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from urllib.parse import urlsplit

from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.assertions.entities.extracted_assertion import AssertionValue
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    canonicalize_http_url,
)


@dataclass(frozen=True, slots=True)
class OfficialPageSnapshot:
    """A bounded HTML page observation; not a claim that its publisher is official."""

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

    def __post_init__(self) -> None:
        for name in ("requested_url", "final_url"):
            normalized_url = canonicalize_http_url(getattr(self, name))
            if not normalized_url.startswith("https://"):
                raise InvalidValueObject("Official-page snapshot URLs must use HTTPS.")
            object.__setattr__(self, name, normalized_url)
        if type(self.status_code) is not int or self.status_code < 100 or self.status_code > 599:
            raise InvalidValueObject("Official-page HTTP status code is invalid.")
        content_type = self.content_type.strip().lower()
        if content_type != "text/html":
            raise InvalidValueObject("Official-page snapshot must contain HTML content.")
        object.__setattr__(self, "content_type", content_type)
        if self.fetched_at.tzinfo is None or self.fetched_at.utcoffset() is None:
            raise InvalidValueObject("Official-page snapshot timestamp must be timezone-aware.")
        if type(self.visible_text) is not str:
            raise InvalidValueObject("Official-page visible text must be a string.")
        if type(self.bytes_received) is not int or self.bytes_received < 0:
            raise InvalidValueObject("Official-page byte count must be a non-negative integer.")
        links = tuple(self.links)
        normalized_links: list[tuple[str, str]] = []
        for link in links:
            if (
                type(link) is not tuple
                or len(link) != 2
                or not all(type(value) is str and value.strip() for value in link)
            ):
                raise InvalidValueObject(
                    "Official-page links must contain non-empty labels and URLs."
                )
            normalized_links.append((link[0].strip(), canonicalize_http_url(link[1])))
        object.__setattr__(self, "links", tuple(normalized_links))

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
        return page_host is not None and page_host.casefold().rstrip(".") == normalized_host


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
        if self.field_path not in {
            "opportunity.organizer",
            "application.opening_date",
            "application.deadline",
            "application.url",
            "eligibility.countries",
            "eligibility.description",
            "opportunity.study_level",
            "funding.description",
            "opportunity.location",
            "opportunity.duration",
            "opportunity.description",
            "opportunity.program_start_date",
            "opportunity.program_end_date",
            "opportunity.cohort_dates",
            "opportunity.dates",
            "eligibility.age",
            "application.requirements",
            "contact.details",
        }:
            raise InvalidValueObject("Unsupported official-page fact field path.")
        if type(self.value) is str and not self.value.strip():
            raise InvalidValueObject("Official-page fact value must not be blank.")
        if type(self.value) not in {str, date}:
            raise InvalidValueObject("Official-page facts must be text or calendar dates.")
        if not self.quote.strip() or not self.locator.strip():
            raise InvalidValueObject(
                "Official-page fact evidence must include a quote and locator."
            )
        normalized_url = canonicalize_http_url(self.source_url)
        if not normalized_url.startswith("https://"):
            raise InvalidValueObject("Official-page fact source URL must use HTTPS.")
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
        if self.field_path not in {
            "opportunity.organizer",
            "application.opening_date",
            "application.deadline",
            "application.url",
            "eligibility.countries",
            "eligibility.description",
            "opportunity.study_level",
            "funding.description",
            "opportunity.location",
            "opportunity.duration",
            "opportunity.description",
            "opportunity.program_start_date",
            "opportunity.program_end_date",
            "opportunity.cohort_dates",
            "opportunity.dates",
            "eligibility.age",
            "application.requirements",
            "contact.details",
        }:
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
            if facts or not self.reason or not self.reason.strip():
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
        """Return one explicit value, or None when absent or disputed."""
        if self.status is not AssertionStatus.EXPLICIT or not self.facts:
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

    def __post_init__(self) -> None:
        if self.field_path not in {
            "opportunity.organizer",
            "application.deadline",
            "application.url",
            "eligibility.countries",
            "eligibility.description",
            "opportunity.study_level",
            "funding.description",
        }:
            raise InvalidValueObject("Unsupported official fact comparison field path.")
        if type(self.status) is not OfficialFactComparisonStatus:
            raise InvalidValueObject("Official fact comparison requires a valid comparison status.")
        if not self.reason.strip():
            raise InvalidValueObject("Official fact comparison requires a reason.")
