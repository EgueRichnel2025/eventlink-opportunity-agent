"""Evidence-bound extraction of minimal LeBoursier catalogue facts."""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import UTC, date, datetime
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

_CONNECTOR_ID = "leboursier-catalogue-web-v1"
_ANALYZER_VERSION = "leboursier-structured-catalogue-v1"
_PROMPT_VERSION = "not_applicable_deterministic_extractor"
_SCHEMA_VERSION = "leboursier-catalogue-assertions-v1"
_CONFIDENCE = Decimal("1")


def _metadata(snippet: str | None) -> Mapping[str, object] | None:
    if snippet is None:
        return None
    try:
        value = json.loads(snippet)
    except json.JSONDecodeError:
        return None
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


class LeBoursierMetadataExtractor:
    """Assert only title and an explicitly listed catalogue deadline.

    The organiser, eligibility, funding amount and application URL are not inferred
    from the aggregator card. They remain unknown until the official programme page
    is inspected independently.
    """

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
            raise InvalidValueObject("LeBoursier extraction requires a LeBoursier catalogue item.")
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
            key="title",
            locator_kind=EvidenceLocatorKind.STRUCTURED_FIELD,
            at=at,
            missing_reason="source_title_unavailable",
        )
        identifier = metadata.get("catalogue_item_id") if metadata else None
        self._append(
            assessments,
            source_item,
            "opportunity.identifier",
            identifier if isinstance(identifier, str) else None,
            key="catalogue_item_id",
            locator_kind=EvidenceLocatorKind.JSON_POINTER,
            at=at,
            missing_reason="catalogue_item_identifier_unavailable",
        )
        deadline: date | None = None
        raw_deadline = metadata.get("source_deadline_date") if metadata else None
        if isinstance(raw_deadline, str):
            try:
                deadline = date.fromisoformat(raw_deadline)
            except ValueError:
                deadline = None
        self._append(
            assessments,
            source_item,
            "application.deadline",
            deadline,
            key="source_deadline_date",
            locator_kind=EvidenceLocatorKind.JSON_POINTER,
            at=at,
            missing_reason="deadline_not_explicitly_available_in_catalogue",
        )
        return tuple(assessments)

    @staticmethod
    def _append(
        assessments: list[FieldAssertionAssessment],
        source_item: SourceItem,
        field_path: str,
        value: AssertionValue | None,
        *,
        key: str,
        locator_kind: EvidenceLocatorKind,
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
        locator = key if locator_kind is EvidenceLocatorKind.STRUCTURED_FIELD else "/" + key
        evidence = Evidence.capture(
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            locator=EvidenceLocator(kind=locator_kind, locator=locator),
            observed_value=value.isoformat() if isinstance(value, date) else str(value),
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


__all__ = ["LeBoursierMetadataExtractor"]
