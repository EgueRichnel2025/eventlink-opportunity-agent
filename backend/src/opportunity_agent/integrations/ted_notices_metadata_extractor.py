"""Evidence-bound extraction of TED contract-notice metadata."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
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

_CONNECTOR_ID = "ted-public-notices-search-api-v3"


def _metadata(snippet: str | None) -> Mapping[str, object] | None:
    if not snippet:
        return None
    try:
        value = json.loads(snippet)
    except json.JSONDecodeError:
        return None
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _date(value: object) -> date | None:
    raw = _text(value)
    if raw is None:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def _observed(value: object) -> str:
    return (
        value.strip()
        if isinstance(value, str)
        else json.dumps(value, ensure_ascii=False, sort_keys=True)
    )


class TedNoticesMetadataExtractor:
    """Extract source fields and transparently map contract notice types to TENDER."""

    analyzer_version = "ted-contract-notice-metadata-v1"
    prompt_version = "not_applicable_deterministic_extractor"
    schema_version = "ted-notice-assertions-v1"
    trusted_identity_field_paths = frozenset({"opportunity.identifier"})

    def extract(
        self, source_item: SourceItem, *, extracted_at: datetime | None = None
    ) -> tuple[FieldAssertionAssessment, ...]:
        if source_item.provenance.connector_id != _CONNECTOR_ID:
            raise InvalidValueObject("TED extraction requires a TED notice source item.")
        at = extracted_at or datetime.now(UTC)
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("Assertion extraction timestamp must be timezone-aware.")
        meta = _metadata(source_item.snippet)
        specs: tuple[
            tuple[str, str, object, Callable[[object], AssertionValue | None], EvidenceLocatorKind],
            ...,
        ] = (
            (
                "opportunity.title",
                "title",
                source_item.title,
                _text,
                EvidenceLocatorKind.STRUCTURED_FIELD,
            ),
            (
                "opportunity.identifier",
                "publication_number",
                meta.get("publication_number") if meta else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "opportunity.organizer",
                "buyer",
                meta.get("buyer") if meta else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "application.deadline",
                "deadline",
                meta.get("deadline") if meta else None,
                _date,
                EvidenceLocatorKind.JSON_POINTER,
            ),
        )
        results: list[FieldAssertionAssessment] = []
        for field_path, key, raw, normalize, kind in specs:
            value = normalize(raw)
            if value is None:
                results.append(
                    FieldAssertionAssessment(
                        field_path=field_path,
                        status=AssertionStatus.MISSING,
                        reason="provider_field_not_present"
                        if meta is not None or key == "title"
                        else "structured_metadata_unavailable",
                    )
                )
                continue
            locator = key if kind is EvidenceLocatorKind.STRUCTURED_FIELD else "/" + key
            evidence = Evidence.capture(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                locator=EvidenceLocator(kind=kind, locator=locator),
                observed_value=_observed(raw),
                at=at,
            )
            assertion = ExtractedAssertion.create(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                field_path=field_path,
                value=cast(AssertionValue, value),
                status=AssertionStatus.EXPLICIT,
                evidence=(evidence,),
                confidence=Decimal(1),
                analyzer_version=self.analyzer_version,
                prompt_version=self.prompt_version,
                schema_version=self.schema_version,
                extracted_at=at,
            )
            results.append(
                FieldAssertionAssessment(
                    field_path=field_path, status=AssertionStatus.EXPLICIT, assertions=(assertion,)
                )
            )

        notice_type = _text(meta.get("notice_type")) if meta else None
        if notice_type is not None:
            evidence = Evidence.capture(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                locator=EvidenceLocator(
                    kind=EvidenceLocatorKind.JSON_POINTER, locator="/notice_type"
                ),
                observed_value=notice_type,
                at=at,
            )
            assertion = ExtractedAssertion.create(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                field_path="opportunity.category",
                value="TENDER",
                status=AssertionStatus.INFERRED,
                evidence=(evidence,),
                confidence=Decimal(1),
                analyzer_version=self.analyzer_version,
                prompt_version=self.prompt_version,
                schema_version=self.schema_version,
                extracted_at=at,
                inference_rule="ted_contract_notice_type_to_tender_v1",
            )
            results.append(
                FieldAssertionAssessment(
                    field_path="opportunity.category",
                    status=AssertionStatus.INFERRED,
                    assertions=(assertion,),
                )
            )
        else:
            results.append(
                FieldAssertionAssessment(
                    field_path="opportunity.category",
                    status=AssertionStatus.MISSING,
                    reason="notice_type_unavailable",
                )
            )
        return tuple(results)


__all__ = ["TedNoticesMetadataExtractor"]
