"""Immutable, source-linked audit record for one official-provider page review."""

from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit

from opportunity_agent.domain.official_verification.entities.official_page_review import (
    OfficialPageFactAssessment,
    OfficialPageFactComparison,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    canonicalize_http_url,
)


@dataclass(frozen=True, slots=True)
class OfficialOpportunityPageReview:
    """Store only page metadata, labelled fact quotations, and comparison outcomes.

    The full HTML and visible page text are intentionally absent from this record.
    """

    review_id: EntityId
    official_source_id: EntityId
    rss_source_id: EntityId
    source_item_id: EntityId
    source_item_version: int
    requested_url: str
    expected_hostname: str
    final_url: str
    fetched_at: datetime
    reviewed_at: datetime
    http_status: int
    content_type: str
    bytes_received: int
    official_analyzer_version: str
    rss_analyzer_version: str
    rss_prompt_version: str
    rss_schema_version: str
    official_assessments: tuple[OfficialPageFactAssessment, ...]
    comparisons: tuple[OfficialPageFactComparison, ...]

    def __post_init__(self) -> None:
        if self.official_source_id == self.rss_source_id:
            raise InvariantViolation(
                "OFFICIAL_REVIEW_SOURCES_MUST_DIFFER",
                "The official provider and RSS aggregator must be distinct sources.",
            )
        if type(self.source_item_version) is not int or self.source_item_version < 1:
            raise InvalidValueObject("Reviewed RSS source item version must be positive.")

        requested_url = canonicalize_http_url(self.requested_url)
        final_url = canonicalize_http_url(self.final_url)
        if not requested_url.startswith("https://") or not final_url.startswith("https://"):
            raise InvalidValueObject("Official page review URLs must use HTTPS.")
        if requested_url != final_url:
            raise InvariantViolation(
                "OFFICIAL_REVIEW_REDIRECT_NOT_APPROVED",
                "A redirected provider page requires a separate reviewed source mapping.",
            )
        expected_hostname = self.expected_hostname.strip().lower().rstrip(".")
        actual_hostname = urlsplit(requested_url).hostname
        if not expected_hostname or actual_hostname != expected_hostname:
            raise InvariantViolation(
                "OFFICIAL_REVIEW_HOSTNAME_MISMATCH",
                "The review URL must match its configured official provider hostname.",
            )
        object.__setattr__(self, "requested_url", requested_url)
        object.__setattr__(self, "final_url", final_url)
        object.__setattr__(self, "expected_hostname", expected_hostname)

        if self.fetched_at.tzinfo is None or self.fetched_at.utcoffset() is None:
            raise InvalidValueObject("Official page fetch timestamp must be timezone-aware.")
        if self.reviewed_at.tzinfo is None or self.reviewed_at.utcoffset() is None:
            raise InvalidValueObject("Official page review timestamp must be timezone-aware.")
        if self.reviewed_at < self.fetched_at:
            raise InvalidValueObject("Review timestamp cannot precede the page fetch timestamp.")
        if self.http_status != 200:
            raise InvalidValueObject("Only successful HTTP 200 page reviews can be recorded.")
        normalized_content_type = self.content_type.strip().lower()
        if normalized_content_type != "text/html":
            raise InvalidValueObject("Official page review content type must be HTML.")
        object.__setattr__(self, "content_type", normalized_content_type)
        if type(self.bytes_received) is not int or self.bytes_received < 0:
            raise InvalidValueObject("Official page byte count must be non-negative.")

        for name in (
            "official_analyzer_version",
            "rss_analyzer_version",
            "rss_prompt_version",
            "rss_schema_version",
        ):
            normalized = getattr(self, name).strip()
            if not normalized:
                raise InvalidValueObject(f"{name} must not be blank.")
            object.__setattr__(self, name, normalized)

        official_assessments = tuple(self.official_assessments)
        comparisons = tuple(self.comparisons)
        if any(type(item) is not OfficialPageFactAssessment for item in official_assessments):
            raise InvalidValueObject("Official review requires official-page fact assessments.")
        if any(type(item) is not OfficialPageFactComparison for item in comparisons):
            raise InvalidValueObject("Official review requires field-level comparisons.")
        if len({item.field_path for item in official_assessments}) != len(official_assessments):
            raise InvariantViolation(
                "OFFICIAL_REVIEW_DUPLICATE_ASSESSMENT",
                "A review cannot repeat an official-page field assessment.",
            )
        if len({item.field_path for item in comparisons}) != len(comparisons):
            raise InvariantViolation(
                "OFFICIAL_REVIEW_DUPLICATE_COMPARISON",
                "A review cannot repeat a field comparison.",
            )
        if any(
            fact.source_url != final_url
            for assessment in official_assessments
            for fact in assessment.facts
        ):
            raise InvariantViolation(
                "OFFICIAL_REVIEW_EVIDENCE_URL_MISMATCH",
                "Every stored provider fact must point to the reviewed provider page.",
            )
        object.__setattr__(self, "official_assessments", official_assessments)
        object.__setattr__(self, "comparisons", comparisons)

    @classmethod
    def create(
        cls,
        *,
        official_source_id: EntityId,
        rss_source_id: EntityId,
        source_item_id: EntityId,
        source_item_version: int,
        requested_url: str,
        expected_hostname: str,
        final_url: str,
        fetched_at: datetime,
        reviewed_at: datetime,
        http_status: int,
        content_type: str,
        bytes_received: int,
        official_analyzer_version: str,
        rss_analyzer_version: str,
        rss_prompt_version: str,
        rss_schema_version: str,
        official_assessments: tuple[OfficialPageFactAssessment, ...],
        comparisons: tuple[OfficialPageFactComparison, ...],
    ) -> OfficialOpportunityPageReview:
        """Create an immutable audit record with a new review identifier."""
        return cls(
            review_id=new_entity_id(),
            official_source_id=official_source_id,
            rss_source_id=rss_source_id,
            source_item_id=source_item_id,
            source_item_version=source_item_version,
            requested_url=requested_url,
            expected_hostname=expected_hostname,
            final_url=final_url,
            fetched_at=fetched_at,
            reviewed_at=reviewed_at,
            http_status=http_status,
            content_type=content_type,
            bytes_received=bytes_received,
            official_analyzer_version=official_analyzer_version,
            rss_analyzer_version=rss_analyzer_version,
            rss_prompt_version=rss_prompt_version,
            rss_schema_version=rss_schema_version,
            official_assessments=official_assessments,
            comparisons=comparisons,
        )
