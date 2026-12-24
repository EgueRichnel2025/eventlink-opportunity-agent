"""Evidence-bound extraction of the structured Grants.gov metadata we retain.

The adapter intentionally does not persist the full official synopsis. This
extractor therefore consumes only SourceItem.title and the whitelisted JSON
metadata already present in SourceItem.snippet; it never fetches or reconstructs
the synopsis.
"""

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
from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    AssertionValue,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_items.entities.source_item import SourceItem

_GRANTS_GOV_CONNECTOR_ID = "grants-gov-api-v1"
_ANALYZER_VERSION = "grants-gov-structured-metadata-v1"
_PROMPT_VERSION = "not_applicable_deterministic_extractor"
_SCHEMA_VERSION = "grants-gov-assertions-v1"
_CONFIDENCE = Decimal(1)


def _decode_metadata(snippet: str | None) -> Mapping[str, object] | None:
    if snippet is None:
        return None
    try:
        decoded = json.loads(snippet)
    except json.JSONDecodeError:
        return None
    if not isinstance(decoded, dict):
        return None
    return cast(Mapping[str, object], decoded)


def _text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    return normalized or None


def _strings(value: object) -> tuple[str, ...] | None:
    if not isinstance(value, list) or not value:
        return None
    items = cast(list[object], value)
    normalized = tuple(item.strip() for item in items if isinstance(item, str) and item.strip())
    if len(normalized) != len(items):
        return None
    return normalized or None


def _date(value: object) -> date | None:
    text = _text(value)
    if text is None:
        return None
    for pattern in ("%m/%d/%Y", "%Y-%m-%d-%H-%M-%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    return None


def _boolean(value: object) -> bool | None:
    return value if type(value) is bool else None


def _observed_value(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _json_pointer(key: str) -> str:
    return "/" + key.replace("~", "~0").replace("/", "~1")


class GrantsGovMetadataExtractor:
    """Map retained provider fields to explicit, source-versioned assertions."""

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
        """Return explicit assertions and explained missing-field assessments.

        All values are copied from one immutable source-item version. The
        extractor never infers values and never treats an absent field as false.
        """
        if source_item.provenance.connector_id != _GRANTS_GOV_CONNECTOR_ID:
            raise InvalidValueObject(
                "Grants.gov metadata extraction requires a Grants.gov source item."
            )

        at = extracted_at or datetime.now(UTC)
        metadata = _decode_metadata(source_item.snippet)
        metadata_missing_reason = (
            "structured_metadata_unavailable"
            if source_item.snippet is None
            else "structured_metadata_invalid"
        )

        specifications: tuple[
            tuple[
                str,
                str,
                object,
                Callable[[object], AssertionValue | None],
                EvidenceLocatorKind,
                str,
            ],
            ...,
        ] = (
            (
                "opportunity.title",
                "title",
                source_item.title,
                _text,
                EvidenceLocatorKind.STRUCTURED_FIELD,
                "source_title_unavailable",
            ),
            (
                "opportunity.identifier",
                "opportunity_number",
                metadata.get("opportunity_number") if metadata is not None else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "opportunity.organizer",
                "agency_name",
                metadata.get("agency_name") if metadata is not None else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "opportunity.status",
                "opportunity_status",
                metadata.get("opportunity_status") if metadata is not None else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "application.open_date",
                "open_date",
                metadata.get("open_date") if metadata is not None else None,
                _date,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "application.deadline",
                "close_date",
                metadata.get("close_date") if metadata is not None else None,
                _date,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "eligibility.applicant_types",
                "applicant_types",
                metadata.get("applicant_types") if metadata is not None else None,
                _strings,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "eligibility.description",
                "eligibility_text",
                metadata.get("eligibility_text") if metadata is not None else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "funding.instruments",
                "funding_instruments",
                metadata.get("funding_instruments") if metadata is not None else None,
                _strings,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "funding.categories",
                "funding_categories",
                metadata.get("funding_categories") if metadata is not None else None,
                _strings,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "funding.award_floor",
                "award_floor",
                metadata.get("award_floor") if metadata is not None else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "funding.award_ceiling",
                "award_ceiling",
                metadata.get("award_ceiling") if metadata is not None else None,
                _text,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
            (
                "funding.cost_sharing",
                "cost_sharing",
                metadata.get("cost_sharing") if metadata is not None else None,
                _boolean,
                EvidenceLocatorKind.JSON_POINTER,
                metadata_missing_reason,
            ),
        )

        assessments: list[FieldAssertionAssessment] = []
        for (
            field_path,
            provider_key,
            raw_value,
            normalize,
            locator_kind,
            missing_reason,
        ) in specifications:
            value = normalize(raw_value)
            if value is None:
                reason = (
                    "provider_date_unparseable"
                    if provider_key in {"open_date", "close_date"} and _text(raw_value) is not None
                    else (
                        "provider_field_not_present"
                        if metadata is not None or provider_key == "title"
                        else missing_reason
                    )
                )
                assessments.append(
                    FieldAssertionAssessment(
                        field_path=field_path,
                        status=AssertionStatus.MISSING,
                        reason=reason,
                    )
                )
                continue

            locator = (
                provider_key
                if locator_kind is EvidenceLocatorKind.STRUCTURED_FIELD
                else _json_pointer(provider_key)
            )
            evidence = Evidence.capture(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                locator=EvidenceLocator(kind=locator_kind, locator=locator),
                observed_value=_observed_value(raw_value),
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
