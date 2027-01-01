"""Deterministic extraction of labelled metadata from JubaJobs RSS entries."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal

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
from opportunity_agent.integrations.jubajobs_rss_connector import CONNECTOR_IDS

_ANALYZER_VERSION = "jubajobs-rss-metadata-v1"
_PROMPT_VERSION = "not_applicable_deterministic_extractor"
_SCHEMA_VERSION = "jubajobs-feed-assertions-v1"


class JubaJobsMetadataExtractor:
    """Extract only facts visible in the feed; no generative summaries or eligibility guesses."""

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
        connector_id = source_item.provenance.connector_id
        if connector_id not in CONNECTOR_IDS.values():
            raise InvalidValueObject("JubaJobs extraction requires a JubaJobs RSS source item.")
        at = extracted_at or datetime.now(UTC)
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("Assertion extraction timestamp must be timezone-aware.")

        assessments: list[FieldAssertionAssessment] = []
        self._append(
            assessments,
            source_item,
            "opportunity.title",
            source_item.title,
            quote=source_item.title,
            at=at,
            missing_reason="source_title_unavailable",
        )

        metadata = {}
        if source_item.snippet:
            try:
                decoded = json.loads(source_item.snippet)
                if isinstance(decoded, dict):
                    metadata = decoded
            except json.JSONDecodeError:
                metadata = {}
        text = " ".join((source_item.normalized_text or "").split())
        marker = "JubaJobs category:"
        category = None
        if marker in text:
            text, category_text = text.rsplit(marker, 1)
            category = category_text.strip() or None
        description = text.strip() or None
        self._append(
            assessments,
            source_item,
            "opportunity.description",
            description,
            quote=description,
            at=at,
            missing_reason="feed_description_unavailable",
        )
        organizer = (
            metadata.get("employer") or metadata.get("contracting_authority")
            if metadata.get("source_feed_type") in {"jobs", "tenders"}
            else None
        )
        self._append(
            assessments,
            source_item,
            "opportunity.organizer",
            organizer,
            quote=organizer,
            at=at,
            missing_reason="organizer_not_explicitly_separated_in_feed",
        )
        self._append(
            assessments,
            source_item,
            "opportunity.category",
            category,
            quote=f"{marker} {category}" if category else None,
            at=at,
            missing_reason="feed_category_unavailable",
        )

        # The feed's listing date is not the application deadline. Only the literal
        # "Closes YYYY-MM-DD" statement is interpreted as a closing date.
        deadline = None
        deadline_quote = None
        close_date = metadata.get("close_date")
        if isinstance(close_date, str):
            try:
                deadline = date.fromisoformat(close_date)
                deadline_quote = f"Closes {close_date}"
            except ValueError:
                pass
        self._append(
            assessments,
            source_item,
            "application.deadline",
            deadline,
            quote=deadline_quote,
            at=at,
            missing_reason="feed_closing_date_unavailable_or_unparseable",
        )
        return tuple(assessments)

    def _append(
        self,
        assessments: list[FieldAssertionAssessment],
        source_item: SourceItem,
        field_path: str,
        value: AssertionValue | None,
        *,
        quote: str | None,
        at: datetime,
        missing_reason: str,
    ) -> None:
        if value is None or quote is None:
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
            locator=EvidenceLocator(
                kind=EvidenceLocatorKind.TEXT_QUOTE,
                locator="normalized_text",
                quote=quote,
            ),
            observed_value=quote,
            at=at,
        )
        assertion = ExtractedAssertion.create(
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            field_path=field_path,
            value=value,
            status=AssertionStatus.EXPLICIT,
            evidence=(evidence,),
            confidence=Decimal("1"),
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


__all__ = ["JubaJobsMetadataExtractor"]
