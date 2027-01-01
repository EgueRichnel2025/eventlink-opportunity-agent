"""Evidence-bound assertions for the compact metadata returned by edX's Catalog API."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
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

_CONNECTOR_ID = "edx-course-catalog-api-v1"
_ANALYZER_VERSION = "edx-course-catalog-structured-metadata-v1"
_PROMPT_VERSION = "not_applicable_deterministic_extractor"
_SCHEMA_VERSION = "edx-course-assertions-v1"
_CONFIDENCE = Decimal(1)


def _decode_metadata(snippet: str | None) -> Mapping[str, object] | None:
    if snippet is None:
        return None
    try:
        decoded = json.loads(snippet)
    except json.JSONDecodeError:
        return None
    return cast(Mapping[str, object], decoded) if isinstance(decoded, dict) else None


def _text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = " ".join(value.split())
    return normalized or None


def _organizations(value: object) -> str | None:
    if not isinstance(value, list):
        return None
    labels = tuple(
        label for item in cast(list[object], value) if (label := _text(item)) is not None
    )
    return ", ".join(dict.fromkeys(labels)) or None


def _json_pointer(key: str) -> str:
    return "/" + key.replace("~", "~0").replace("/", "~1")


def _observed_value(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class EdXCourseCatalogMetadataExtractor:
    """Turn only the connector's retained structured metadata into explicit assertions."""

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
        if source_item.provenance.connector_id != _CONNECTOR_ID:
            raise InvalidValueObject(
                "edX metadata extraction requires an edX Course Catalog source item."
            )
        at = extracted_at or datetime.now(UTC)
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("edX assertion extraction timestamp must be timezone-aware.")

        metadata = _decode_metadata(source_item.snippet)
        metadata_missing_reason = (
            "structured_metadata_unavailable"
            if source_item.snippet is None
            else "structured_metadata_invalid"
        )
        specifications: tuple[
            tuple[str, str, object, Callable[[object], AssertionValue | None]], ...
        ] = (
            ("opportunity.title", "title", source_item.title, _text),
            (
                "opportunity.organizer",
                "organizations",
                metadata.get("organizations") if metadata is not None else None,
                _organizations,
            ),
            (
                "opportunity.study_level",
                "level",
                metadata.get("level") if metadata is not None else None,
                _text,
            ),
            (
                "application.url",
                "official_course_url",
                metadata.get("official_course_url") if metadata is not None else None,
                _text,
            ),
        )
        assessments: list[FieldAssertionAssessment] = []
        for field_path, provider_key, raw_value, normalizer in specifications:
            value = normalizer(raw_value)
            if value is None:
                assessments.append(
                    FieldAssertionAssessment(
                        field_path=field_path,
                        status=AssertionStatus.MISSING,
                        reason=(
                            "provider_field_not_present"
                            if metadata is not None or provider_key == "title"
                            else metadata_missing_reason
                        ),
                    )
                )
                continue
            evidence = Evidence.capture(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                locator=EvidenceLocator(
                    kind=(
                        EvidenceLocatorKind.STRUCTURED_FIELD
                        if provider_key == "title"
                        else EvidenceLocatorKind.JSON_POINTER
                    ),
                    locator=(
                        provider_key if provider_key == "title" else _json_pointer(provider_key)
                    ),
                ),
                observed_value=_observed_value(raw_value),
                at=at,
            )
            assertion = ExtractedAssertion.create(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                field_path=field_path,
                value=cast(AssertionValue, value),
                status=AssertionStatus.EXPLICIT,
                evidence=(evidence,),
                confidence=_CONFIDENCE,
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


__all__ = ["EdXCourseCatalogMetadataExtractor"]
