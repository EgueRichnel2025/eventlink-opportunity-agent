"""Deterministic assertion extractor for Opportunities for Africans RSS metadata."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal
from typing import cast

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

_CONNECTOR_ID = "opportunities-for-africans-rss-v1"
_ANALYZER_VERSION = "ofa-rss-structured-metadata-v1"
_PROMPT_VERSION = "not_applicable_deterministic_extractor"
_SCHEMA_VERSION = "ofa-rss-assertions-v1"
_CONFIDENCE = Decimal("1")


def _metadata(snippet: str | None) -> Mapping[str, object] | None:
    if snippet is None:
        return None
    try:
        value = json.loads(snippet)
    except json.JSONDecodeError:
        return None
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


class OpportunitiesForAfricansMetadataExtractor:
    """Assert only the post title, publisher ID and the first feed category."""

    analyzer_version = _ANALYZER_VERSION
    prompt_version = _PROMPT_VERSION
    schema_version = _SCHEMA_VERSION
    trusted_identity_field_paths = frozenset({"opportunity.identifier"})

    def extract(
        self,
        source_item: SourceItem,
        *,
        extracted_at: datetime | None = None,
    ) -> tuple[FieldAssertionAssessment, ...]:
        if source_item.provenance.connector_id != _CONNECTOR_ID:
            raise InvalidValueObject("OFA extraction requires an Opportunities for Africans item.")
        at = extracted_at or datetime.now(UTC)
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("Assertion extraction timestamp must be timezone-aware.")
        metadata = _metadata(source_item.snippet)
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
            "opportunity.identifier",
            metadata.get("source_post_id") if metadata else None,
            locator=EvidenceLocator(
                kind=EvidenceLocatorKind.JSON_POINTER, locator="/source_post_id"
            ),
            at=at,
            missing_reason="publisher_post_identifier_unavailable",
        )
        self._append(
            assessments,
            source_item,
            "opportunity.category",
            metadata.get("primary_category") if metadata else None,
            locator=EvidenceLocator(
                kind=EvidenceLocatorKind.JSON_POINTER, locator="/primary_category"
            ),
            at=at,
            missing_reason="publisher_category_unavailable",
        )
        return tuple(assessments)

    @staticmethod
    def _append(
        assessments: list[FieldAssertionAssessment],
        source_item: SourceItem,
        field_path: str,
        value: AssertionValue | None,
        *,
        locator: EvidenceLocator,
        at: datetime,
        missing_reason: str,
    ) -> None:
        if value is None or (isinstance(value, str) and not value.strip()):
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
            observed_value=str(value),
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
            analyzer_version=_ANALYZER_VERSION,
            prompt_version=_PROMPT_VERSION,
            schema_version=_SCHEMA_VERSION,
            extracted_at=at,
        )
        assessments.append(
            FieldAssertionAssessment(
                field_path=field_path,
                status=AssertionStatus.EXPLICIT,
                assertions=(assertion,),
            )
        )


__all__ = ["OpportunitiesForAfricansMetadataExtractor"]
