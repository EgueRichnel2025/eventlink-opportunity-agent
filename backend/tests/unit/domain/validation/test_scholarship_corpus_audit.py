"""Tests for the offline scholarship corpus audit utility."""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

_BACKEND_ROOT = Path(__file__).parents[4]
_AUDIT_SCRIPT = _BACKEND_ROOT / "scripts" / "validation" / "audit_scholarship_corpora.py"
_AUDIT_SPEC = importlib.util.spec_from_file_location(
    "scholarship_corpus_audit",
    _AUDIT_SCRIPT,
)
assert _AUDIT_SPEC is not None and _AUDIT_SPEC.loader is not None
_AUDIT = importlib.util.module_from_spec(_AUDIT_SPEC)
sys.modules[_AUDIT_SPEC.name] = _AUDIT
_AUDIT_SPEC.loader.exec_module(_AUDIT)
_FIXTURES = _BACKEND_ROOT / "tests" / "fixtures" / "validation"


def test_current_scholarship_corpora_pass_the_offline_audit() -> None:
    summary = _AUDIT.audit()

    assert summary == {"synthetic": 56, "grantsgov": 3, "benin_africa": 68}


def test_audit_accepts_a_deadline_that_falls_on_the_observation_date() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    same_day_case = next(
        case
        for case in cases
        if case["availability_at_observation"] == "published_deadline_not_stated_on_article"
    )
    same_day_case["availability_at_observation"] = "deadline_on_observation_date"
    same_day_case["application_deadline"] = payload["observed_at"]

    _AUDIT._validate_benin_africa(payload, cases)


@pytest.mark.parametrize("deadline", ["2026-12-27", "2026-12-29"])
def test_audit_rejects_a_same_day_deadline_state_with_a_different_date(
    deadline: str,
) -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    same_day_case = next(
        case
        for case in cases
        if case["availability_at_observation"] == "published_deadline_not_stated_on_article"
    )
    same_day_case["availability_at_observation"] = "deadline_on_observation_date"
    same_day_case["application_deadline"] = deadline

    with pytest.raises(_AUDIT.CorpusAuditError, match="same-day deadline must equal observed_at"):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_a_same_day_deadline_without_an_explicit_date() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    same_day_case = next(
        case
        for case in cases
        if case["availability_at_observation"] == "published_deadline_not_stated_on_article"
    )
    same_day_case["availability_at_observation"] = "deadline_on_observation_date"

    with pytest.raises(
        _AUDIT.CorpusAuditError,
        match="deadline_on_observation_date requires an explicit application_deadline",
    ):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_duplicate_case_identifiers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_path = _FIXTURES / "scholarship_applicant_scope_cases.json"
    synthetic = json.loads(source_path.read_text(encoding="utf-8"))
    synthetic["cases"][1]["case_id"] = synthetic["cases"][0]["case_id"]
    synthetic_path = tmp_path / "synthetic.json"
    synthetic_path.write_text(json.dumps(synthetic), encoding="utf-8")

    grants_path = tmp_path / "grantsgov.json"
    grants_path.write_bytes((_FIXTURES / "scholarship_grantsgov_observed_cases.json").read_bytes())
    benin_path = tmp_path / "benin.json"
    benin_path.write_bytes(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_bytes()
    )
    corpora = dict(_AUDIT.CORPORA)
    corpora["synthetic"] = (
        synthetic_path,
        "scholarship-applicant-scope-corpus-v1",
        "synthetic_annotated_test_cases",
    )
    corpora["grantsgov"] = (
        grants_path,
        "grantsgov-scholarship-observations-v1",
        "source_derived_observations",
    )
    corpora["benin_africa"] = (
        benin_path,
        "benin-africa-scholarship-observations-v1",
        "source_derived_official_notices_and_programme_guidance",
    )
    monkeypatch.setattr(_AUDIT, "CORPORA", corpora)

    with pytest.raises(_AUDIT.CorpusAuditError, match="case_id values must be unique"):
        _AUDIT.audit()


def test_audit_rejects_a_historical_record_with_a_future_deadline() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    historical_case = next(
        case for case in cases if case["availability_at_observation"] == "closed_historical"
    )
    historical_case["application_deadline"] = "2027-12-31"

    with pytest.raises(_AUDIT.CorpusAuditError, match="historical deadline is after observed_at"):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_a_scheduled_call_without_an_opening_date() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    scheduled_case = next(
        case for case in cases if case["availability_at_observation"] == "scheduled_opening"
    )
    scheduled_case["application_opening_date"] = None

    with pytest.raises(
        _AUDIT.CorpusAuditError,
        match="scheduled opening requires application_opening_date",
    ):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_a_fake_deadline_for_programme_guidance_without_a_current_call() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    guidance_case = next(
        case
        for case in cases
        if case["availability_at_observation"] == "programme_guidance_no_current_call"
    )
    guidance_case["application_deadline"] = "2027-03-01"

    with pytest.raises(
        _AUDIT.CorpusAuditError,
        match="programme guidance without current call must not claim a deadline",
    ):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_a_non_qualified_official_source_url() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    cases[0]["official_source_url"] = "https://"

    with pytest.raises(
        _AUDIT.CorpusAuditError,
        match="official_source_url must be a fully-qualified HTTPS URL",
    ):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_a_non_iso_official_publication_date() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    cases[0]["source_date"] = "28/12/2026"

    with pytest.raises(_AUDIT.CorpusAuditError, match="source_date is not a valid ISO date"):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_an_open_call_that_has_not_opened_yet() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    open_case = next(case for case in cases if case["availability_at_observation"] == "open")
    open_case["application_opening_date"] = "2027-01-02"

    with pytest.raises(
        _AUDIT.CorpusAuditError,
        match="open call has an opening date after observed_at",
    ):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_an_application_opening_date_after_its_deadline() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    open_case = next(
        case for case in cases if case["availability_at_observation"] == "scheduled_opening"
    )
    open_case["application_opening_date"] = (
        date.fromisoformat(open_case["application_deadline"][:10]) + timedelta(days=1)
    ).isoformat()

    with pytest.raises(
        _AUDIT.CorpusAuditError,
        match="application opening date is after the deadline",
    ):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_a_source_publication_date_after_observation_date() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    cases[0]["source_date"] = "2027-01-01"

    with pytest.raises(
        _AUDIT.CorpusAuditError,
        match="source publication date is after observed_at",
    ):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_a_malformed_supporting_official_url() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    cases[0]["supporting_source_urls"] = ["https://"]

    with pytest.raises(
        _AUDIT.CorpusAuditError,
        match="supporting_source_urls must be HTTPS URL strings",
    ):
        _AUDIT._validate_benin_africa(payload, cases)


def test_audit_accepts_closed_applications_with_a_future_selection_event() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    record = next(
        case
        for case in cases
        if case["availability_at_observation"] == "programme_guidance_no_current_call"
    )
    record["availability_at_observation"] = "application_closed_selection_pending"
    record["application_deadline"] = None
    record["selection_event_date"] = "2027-01-09"

    _AUDIT._validate_benin_africa(payload, cases)


def test_audit_rejects_selection_pending_without_a_selection_event_date() -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    record = next(
        case
        for case in cases
        if case["availability_at_observation"] == "programme_guidance_no_current_call"
    )
    record["availability_at_observation"] = "application_closed_selection_pending"
    record["application_deadline"] = None

    with pytest.raises(
        _AUDIT.CorpusAuditError,
        match="application_closed_selection_pending requires selection_event_date",
    ):
        _AUDIT._validate_benin_africa(payload, cases)


@pytest.mark.parametrize("selection_date", ["2026-12-27", "2026-12-28"])
def test_audit_rejects_selection_event_not_after_observation(selection_date: str) -> None:
    payload = json.loads(
        (_FIXTURES / "scholarship_benin_africa_observed_cases.json").read_text(encoding="utf-8")
    )
    cases = copy.deepcopy(payload["cases"])
    record = next(
        case
        for case in cases
        if case["availability_at_observation"] == "programme_guidance_no_current_call"
    )
    record["availability_at_observation"] = "application_closed_selection_pending"
    record["application_deadline"] = None
    record["selection_event_date"] = selection_date

    with pytest.raises(
        _AUDIT.CorpusAuditError,
        match="pending selection event must be after observed_at",
    ):
        _AUDIT._validate_benin_africa(payload, cases)
