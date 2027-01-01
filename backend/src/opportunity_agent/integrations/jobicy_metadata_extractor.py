"""Evidence-bound extraction of retained Jobicy job-listing metadata."""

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

_CONNECTOR_ID = "jobicy-public-jobs-api-v1"
_ANALYZER_VERSION = "jobicy-structured-metadata-v1"
_PROMPT_VERSION = "not_applicable_deterministic_extractor"
_SCHEMA_VERSION = "jobicy-assertions-v1"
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
    normalized = value.strip()
    return normalized or None


def _pointer(key: str) -> str:
    return "/" + key.replace("~", "~0").replace("/", "~1")


class JobicyMetadataExtractor:
    """Extract only title, employer and the provider-supplied short excerpt.

    Geographic availability, scheduled expiry, and salary remain provider metadata
    unless a dedicated, explicitly approved canonical field mapping is introduced.
    In particular, expiry is not converted into an application deadline.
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
            raise InvalidValueObject("Jobicy metadata extraction requires a Jobicy source item.")
        at = extracted_at or datetime.now(UTC)
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("Assertion extraction timestamp must be timezone-aware.")

        metadata = _metadata(source_item.snippet)
        missing_reason = (
            "structured_metadata_unavailable"
            if source_item.snippet is None
            else "structured_metadata_invalid"
        )
        specifications: tuple[tuple[str, str, object, EvidenceLocatorKind], ...] = (
            ("opportunity.title", "title", source_item.title, EvidenceLocatorKind.STRUCTURED_FIELD),
            (
                "opportunity.identifier",
                "provider_job_id",
                metadata.get("provider_job_id") if metadata is not None else None,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "opportunity.organizer",
                "employer",
                metadata.get("employer") if metadata is not None else None,
                EvidenceLocatorKind.JSON_POINTER,
            ),
            (
                "opportunity.description",
                "excerpt",
                metadata.get("excerpt") if metadata is not None else None,
                EvidenceLocatorKind.JSON_POINTER,
            ),
        )
        assessments: list[FieldAssertionAssessment] = []
        for field_path, key, raw, kind in specifications:
            value: AssertionValue | None
            if field_path == "opportunity.identifier":
                value = (
                    str(raw) if isinstance(raw, int) and not isinstance(raw, bool) else _text(raw)
                )
            else:
                value = _text(raw)
            if value is None:
                reason = (
                    "provider_field_not_present"
                    if metadata is not None or field_path == "opportunity.title"
                    else missing_reason
                )
                assessments.append(
                    FieldAssertionAssessment(
                        field_path=field_path,
                        status=AssertionStatus.MISSING,
                        reason=reason,
                    )
                )
                continue
            locator = "title" if kind is EvidenceLocatorKind.STRUCTURED_FIELD else _pointer(key)
            observed = str(raw).strip()
            evidence = Evidence.capture(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                locator=EvidenceLocator(kind=kind, locator=locator),
                observed_value=observed,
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


__all__ = ["JobicyMetadataExtractor"]
