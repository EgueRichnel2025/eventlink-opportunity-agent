"""Validate scholarship applicant-scope fixtures without network or database access."""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "validation"

CORPORA = {
    "synthetic": (
        FIXTURES / "scholarship_applicant_scope_cases.json",
        "scholarship-applicant-scope-corpus-v1",
        "synthetic_annotated_test_cases",
    ),
    "grantsgov": (
        FIXTURES / "scholarship_grantsgov_observed_cases.json",
        "grantsgov-scholarship-observations-v1",
        "source_derived_observations",
    ),
    "benin_africa": (
        FIXTURES / "scholarship_benin_africa_observed_cases.json",
        "benin-africa-scholarship-observations-v1",
        "source_derived_official_notices_and_programme_guidance",
    ),
}

ALLOWED_STATUSES = {
    "ACCEPTED_FOR_DEDUPLICATION",
    "NEEDS_REVIEW",
    "INSUFFICIENT_EVIDENCE",
}
ALLOWED_AVAILABILITY = {
    "open",
    "closed_historical",
    "deadline_on_observation_date",
    "scheduled_opening",
    "published_deadline_not_stated_on_article",
    "partner_specific_deadlines",
    "programme_specific_deadlines",
    "programme_guidance_no_current_call",
    "application_closed_selection_pending",
}


class CorpusAuditError(ValueError):
    """Raised when a scholarship fixture violates its versioned data contract."""


def _require_string(case: Mapping[str, Any], field: str, case_id: str) -> str:
    value = case.get(field)
    if not isinstance(value, str) or not value.strip():
        raise CorpusAuditError(f"{case_id}: {field} must be a non-empty string")
    return value


def _parse_iso_date(value: str, *, case_id: str, field: str) -> date:
    try:
        if "T" in value:
            return datetime.fromisoformat(value).date()
        return date.fromisoformat(value)
    except ValueError as exc:
        raise CorpusAuditError(f"{case_id}: {field} is not a valid ISO date/datetime") from exc


def _load_corpus(name: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    path, expected_schema, expected_kind = CORPORA[name]
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CorpusAuditError(f"{path}: could not read valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise CorpusAuditError(f"{path}: root must be a JSON object")
    if payload.get("schema_version") != expected_schema:
        raise CorpusAuditError(
            f"{path}: expected schema_version {expected_schema!r}, "
            f"got {payload.get('schema_version')!r}"
        )
    if payload.get("corpus_kind") != expected_kind:
        raise CorpusAuditError(
            f"{path}: expected corpus_kind {expected_kind!r}, got {payload.get('corpus_kind')!r}"
        )
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        raise CorpusAuditError(f"{path}: cases must be a non-empty array")
    if not all(isinstance(case, dict) for case in cases):
        raise CorpusAuditError(f"{path}: every case must be an object")
    return payload, cases


def _validate_common(case: Mapping[str, Any], *, name: str) -> str:
    case_id = _require_string(case, "case_id", name)
    status = _require_string(case, "expected_status", case_id)
    if status not in ALLOWED_STATUSES:
        raise CorpusAuditError(f"{case_id}: unsupported expected_status {status!r}")
    _require_string(case, "annotation", case_id)
    applicant_types = case.get("applicant_types")
    if isinstance(applicant_types, str):
        if not applicant_types.strip():
            raise CorpusAuditError(f"{case_id}: applicant_types must not be blank")
    elif isinstance(applicant_types, list):
        if not applicant_types or not all(
            isinstance(value, str) and value.strip() for value in applicant_types
        ):
            raise CorpusAuditError(
                f"{case_id}: applicant_types list must contain non-empty strings"
            )
    else:
        raise CorpusAuditError(f"{case_id}: applicant_types must be a string or string array")
    description = case.get("eligibility_description")
    if description is not None and not isinstance(description, str):
        raise CorpusAuditError(f"{case_id}: eligibility_description must be string or null")
    reason = case.get("expected_reason")
    if reason is not None and (not isinstance(reason, str) or not reason.strip()):
        raise CorpusAuditError(f"{case_id}: expected_reason must be a non-empty string or null")
    return case_id


def _validate_synthetic(cases: Sequence[dict[str, Any]]) -> None:
    for case in cases:
        case_id = _validate_common(case, name="synthetic")
        language = _require_string(case, "language", case_id)
        if not isinstance(case.get("applicant_types"), str):
            raise CorpusAuditError(f"{case_id}: synthetic applicant_types must be a string")
        if language not in {"en", "fr"}:
            raise CorpusAuditError(f"{case_id}: unsupported language {language!r}")


def _validate_grantsgov(cases: Sequence[dict[str, Any]]) -> None:
    for case in cases:
        case_id = _validate_common(case, name="grantsgov")
        _require_string(case, "title", case_id)
        _require_string(case, "opportunity_number", case_id)
        url = _require_string(case, "official_detail_url", case_id)
        if not url.startswith("https://www.grants.gov/search-results-detail/"):
            raise CorpusAuditError(f"{case_id}: official_detail_url is not a Grants.gov detail URL")
        if case.get("expected_status") != "NEEDS_REVIEW":
            raise CorpusAuditError(
                f"{case_id}: current observed Grants.gov cases must remain in review"
            )


def _validate_benin_africa(
    payload: Mapping[str, Any],
    cases: Sequence[dict[str, Any]],
) -> None:
    observed_value = _require_string(payload, "observed_at", "benin_africa corpus")
    observed_at = _parse_iso_date(
        observed_value,
        case_id="benin_africa corpus",
        field="observed_at",
    )
    for case in cases:
        case_id = _validate_common(case, name="benin_africa")
        _require_string(case, "programme_title", case_id)
        _require_string(case, "source_provider", case_id)
        _require_string(case, "source_title", case_id)
        _require_string(case, "application_channel", case_id)
        url = _require_string(case, "official_source_url", case_id)
        parsed_url = urlparse(url)
        if parsed_url.scheme != "https" or not parsed_url.netloc:
            raise CorpusAuditError(
                f"{case_id}: official_source_url must be a fully-qualified HTTPS URL"
            )
        document_url = case.get("official_document_url")
        if document_url is not None:
            if not isinstance(document_url, str):
                raise CorpusAuditError(f"{case_id}: official_document_url must be a string or null")
            parsed_document_url = urlparse(document_url)
            if parsed_document_url.scheme != "https" or not parsed_document_url.netloc:
                raise CorpusAuditError(
                    f"{case_id}: official_document_url must be a fully-qualified HTTPS URL"
                )
        language = _require_string(case, "language", case_id)
        if language not in {"en", "fr"}:
            raise CorpusAuditError(f"{case_id}: unsupported language {language!r}")
        availability = _require_string(case, "availability_at_observation", case_id)
        if availability not in ALLOWED_AVAILABILITY:
            raise CorpusAuditError(f"{case_id}: unsupported availability {availability!r}")

        source_date_value = case.get("source_date")
        if source_date_value is not None:
            if not isinstance(source_date_value, str):
                raise CorpusAuditError(f"{case_id}: source_date must be a string or null")
            source_date = _parse_iso_date(
                source_date_value,
                case_id=case_id,
                field="source_date",
            )
            if source_date > observed_at:
                raise CorpusAuditError(f"{case_id}: source publication date is after observed_at")
        supporting_urls = case.get("supporting_source_urls", [])
        if not isinstance(supporting_urls, list) or not all(
            isinstance(item, str)
            and urlparse(item).scheme == "https"
            and bool(urlparse(item).netloc)
            for item in supporting_urls
        ):
            raise CorpusAuditError(f"{case_id}: supporting_source_urls must be HTTPS URL strings")

        opening_value = case.get("application_opening_date")
        opening_date: date | None = None
        if opening_value is not None:
            if not isinstance(opening_value, str):
                raise CorpusAuditError(
                    f"{case_id}: application_opening_date must be a string or null"
                )
            opening_date = _parse_iso_date(
                opening_value,
                case_id=case_id,
                field="application_opening_date",
            )
            if availability == "scheduled_opening" and opening_date <= observed_at:
                raise CorpusAuditError(f"{case_id}: scheduled opening is not after observed_at")
            if (
                availability in {"open", "closed_historical", "deadline_on_observation_date"}
                and opening_date > observed_at
            ):
                raise CorpusAuditError(
                    f"{case_id}: {availability} call has an opening date after observed_at"
                )

        if availability == "scheduled_opening" and opening_value is None:
            raise CorpusAuditError(
                f"{case_id}: scheduled opening requires application_opening_date"
            )

        selection_event_value = case.get("selection_event_date")
        if availability == "application_closed_selection_pending":
            if not isinstance(selection_event_value, str) or not selection_event_value.strip():
                raise CorpusAuditError(
                    f"{case_id}: application_closed_selection_pending requires selection_event_date"
                )
            selection_event_date = _parse_iso_date(
                selection_event_value,
                case_id=case_id,
                field="selection_event_date",
            )
            if selection_event_date <= observed_at:
                raise CorpusAuditError(
                    f"{case_id}: pending selection event must be after observed_at"
                )
        elif selection_event_value is not None:
            raise CorpusAuditError(
                f"{case_id}: selection_event_date is only valid for "
                "application_closed_selection_pending"
            )

        deadline_value = case.get("application_deadline")
        if availability == "programme_guidance_no_current_call" and deadline_value is not None:
            raise CorpusAuditError(
                f"{case_id}: programme guidance without current call must not claim a deadline"
            )
        if deadline_value is not None:
            if not isinstance(deadline_value, str):
                raise CorpusAuditError(f"{case_id}: application_deadline must be string or null")
            deadline = _parse_iso_date(
                deadline_value,
                case_id=case_id,
                field="application_deadline",
            )
            if opening_date is not None and opening_date > deadline:
                raise CorpusAuditError(f"{case_id}: application opening date is after the deadline")
            if availability == "open" and deadline <= observed_at:
                raise CorpusAuditError(f"{case_id}: open call deadline is not after observed_at")
            if availability == "deadline_on_observation_date" and deadline != observed_at:
                raise CorpusAuditError(f"{case_id}: same-day deadline must equal observed_at")
            if availability == "closed_historical" and deadline > observed_at:
                raise CorpusAuditError(f"{case_id}: historical deadline is after observed_at")
            if availability == "scheduled_opening" and deadline <= observed_at:
                raise CorpusAuditError(
                    f"{case_id}: scheduled call deadline is not after observed_at"
                )
            if availability == "application_closed_selection_pending" and deadline > observed_at:
                raise CorpusAuditError(
                    f"{case_id}: application-closed selection-pending record has a future "
                    "application deadline"
                )
        elif availability in {
            "open",
            "closed_historical",
            "deadline_on_observation_date",
            "scheduled_opening",
        }:
            raise CorpusAuditError(
                f"{case_id}: {availability} requires an explicit application_deadline"
            )


def audit() -> dict[str, int]:
    """Validate all versioned corpora and return the number of records checked."""
    summary: dict[str, int] = {}
    loaded: dict[str, tuple[dict[str, Any], list[dict[str, Any]]]] = {}
    for name in CORPORA:
        loaded[name] = _load_corpus(name)
        payload, cases = loaded[name]
        case_ids = [_require_string(case, "case_id", name) for case in cases]
        if len(case_ids) != len(set(case_ids)):
            raise CorpusAuditError(f"{name}: case_id values must be unique")
        if name == "synthetic":
            _validate_synthetic(cases)
        elif name == "grantsgov":
            _validate_grantsgov(cases)
        else:
            _validate_benin_africa(payload, cases)
        summary[name] = len(cases)
    return summary


def main() -> int:
    try:
        summary = audit()
    except CorpusAuditError as exc:
        print(f"Scholarship corpus audit failed: {exc}", file=sys.stderr)
        return 1
    total = sum(summary.values())
    print("Scholarship corpus audit passed")
    for name, count in summary.items():
        print(f"  {name}: {count} cases")
    print(f"  total: {total} cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
