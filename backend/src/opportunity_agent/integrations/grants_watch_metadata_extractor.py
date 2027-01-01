"""Evidence-bound extraction of Grants.watch registry metadata only."""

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

_CONNECTOR_ID = "grants-watch-funding-api-v2"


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


def _strings(value: object) -> tuple[str, ...] | None:
    if not isinstance(value, list) or not value:
        return None
    rows = cast(list[object], value)
    normalized = tuple(item.strip() for item in rows if isinstance(item, str) and item.strip())
    return normalized if len(normalized) == len(rows) and normalized else None


def _description(value: object) -> str | None:
    """Keep registry eligibility text as a readable string for the shared assertion schema."""
    if isinstance(value, str):
        return value.strip() or None
    values = _strings(value)
    return "; ".join(values) if values is not None else None


def _observed(value: object) -> str:
    return (
        value.strip()
        if isinstance(value, str)
        else json.dumps(value, ensure_ascii=False, sort_keys=True)
    )


class GrantsWatchMetadataExtractor:
    """Extract facts only from normalized registry fields, never source-page prose."""

    analyzer_version = "grants-watch-registry-metadata-v2"
    prompt_version = "not_applicable_deterministic_extractor"
    schema_version = "grants-watch-assertions-v1"
    trusted_identity_field_paths = frozenset({"opportunity.identifier"})

    def extract(
        self, source_item: SourceItem, *, extracted_at: datetime | None = None
    ) -> tuple[FieldAssertionAssessment, ...]:
        if source_item.provenance.connector_id != _CONNECTOR_ID:
            raise InvalidValueObject("Grants.watch extraction requires a Grants.watch source item.")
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
                "registry_record_id",
                meta.get("registry_record_id") if meta else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "opportunity.organizer",
                "funder",
                meta.get("funder") if meta else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "application.open_date",
                "opens",
                meta.get("opens") if meta else None,
                _date,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "application.deadline",
                "closes",
                meta.get("closes") if meta else None,
                _date,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "application.url",
                "application_url",
                meta.get("application_url") if meta else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "eligibility.description",
                "eligibility",
                meta.get("eligibility") if meta else None,
                _description,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "eligibility.geography",
                "geography",
                meta.get("geography") if meta else None,
                _strings,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "funding.award_ceiling",
                "funding_size",
                meta.get("funding_size") if meta else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
        )
        results: list[FieldAssertionAssessment] = []
        for field_path, key, raw, normalizer, locator_kind in specs:
            value = normalizer(raw)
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
            locator = key if locator_kind is EvidenceLocatorKind.STRUCTURED_FIELD else "/" + key
            evidence = Evidence.capture(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                locator=EvidenceLocator(kind=locator_kind, locator=locator),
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
        return tuple(results)


__all__ = ["GrantsWatchMetadataExtractor"]
