"""Evidence-bound extraction of the whitelisted EU Funding & Tenders search metadata."""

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

_CONNECTOR_ID = "eu-funding-tenders-api-v1"
_ANALYZER_VERSION = "eu-funding-tenders-structured-metadata-v1"
_PROMPT_VERSION = "not_applicable_deterministic_extractor"
_SCHEMA_VERSION = "eu-funding-tenders-assertions-v1"
_CONFIDENCE = Decimal(1)


def _metadata(snippet: str | None) -> Mapping[str, object] | None:
    if snippet is None:
        return None
    try:
        value = json.loads(snippet)
    except json.JSONDecodeError:
        return None
    return cast(Mapping[str, object], value) if isinstance(value, dict) else None


def _text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _strings(value: object) -> tuple[str, ...] | None:
    if not isinstance(value, list) or not value:
        return None
    items = cast(list[object], value)
    normalized = tuple(item.strip() for item in items if isinstance(item, str) and item.strip())
    return normalized if len(normalized) == len(items) and normalized else None


def _date(value: object) -> date | None:
    text = _text(value)
    if text is None:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        for pattern in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(text, pattern).date()
            except ValueError:
                continue
    return None


def _observed(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _pointer(key: str) -> str:
    return "/" + key.replace("~", "~0").replace("/", "~1")


class EUFundingTendersMetadataExtractor:
    """Copy explicit indexed values only; applicant eligibility is never inferred."""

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
            raise InvalidValueObject(
                "EU Funding & Tenders extraction requires an EU Funding & Tenders source item."
            )
        metadata = _metadata(source_item.snippet)
        at = extracted_at or datetime.now(UTC)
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
                "opportunity.organizer",
                "organizer",
                metadata.get("organizer") if metadata else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "opportunity.identifier",
                "topic_identifier",
                metadata.get("topic_identifier") if metadata else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "opportunity.portal_url",
                "portal_url",
                source_item.provenance.original_url,
                _text,
                EvidenceLocatorKind.STRUCTURED_FIELD,
            ),
            (
                "opportunity.status",
                "status_code",
                metadata.get("status_code") if metadata else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "opportunity.call_identifier",
                "call_identifier",
                metadata.get("call_identifier") if metadata else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "opportunity.programme",
                "framework_programme",
                metadata.get("framework_programme") if metadata else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "opportunity.action_types",
                "types_of_action",
                metadata.get("types_of_action") if metadata else None,
                _strings,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "eligibility.applicant_types",
                "applicant_types",
                metadata.get("applicant_types") if metadata else None,
                _strings,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "eligibility.description",
                "eligibility_text",
                metadata.get("eligibility_text") if metadata else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "funding.instruments",
                "funding_instruments",
                metadata.get("funding_instruments") if metadata else None,
                _strings,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "funding.categories",
                "funding_categories",
                metadata.get("funding_categories") if metadata else None,
                _strings,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "funding.award_floor",
                "award_floor",
                metadata.get("award_floor") if metadata else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "funding.award_ceiling",
                "award_ceiling",
                metadata.get("award_ceiling") if metadata else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "application.open_date",
                "start_date",
                metadata.get("start_date") if metadata else None,
                _date,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "application.deadline",
                "deadline_date",
                metadata.get("deadline_date") if metadata else None,
                _date,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "opportunity.publisher_attribution",
                "required_attribution",
                metadata.get("required_attribution") if metadata else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
            ),
        )

        assessments: list[FieldAssertionAssessment] = []
        for field_path, key, raw_value, normalize, locator_kind in specs:
            value = normalize(raw_value)
            if value is None:
                reason = (
                    "structured_metadata_unavailable"
                    if metadata is None and key != "title"
                    else "provider_field_not_present"
                )
                assessments.append(
                    FieldAssertionAssessment(
                        field_path=field_path,
                        status=AssertionStatus.MISSING,
                        reason=reason,
                    )
                )
                continue
            locator = key if locator_kind is EvidenceLocatorKind.STRUCTURED_FIELD else _pointer(key)
            evidence = Evidence.capture(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                locator=EvidenceLocator(kind=locator_kind, locator=locator),
                observed_value=_observed(raw_value),
                at=at,
            )
            assertion = ExtractedAssertion.create(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                field_path=field_path,
                value=value,
                evidence=(evidence,),
                confidence=_CONFIDENCE,
                status=AssertionStatus.EXPLICIT,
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
        return tuple(assessments)


__all__ = ["EUFundingTendersMetadataExtractor"]
