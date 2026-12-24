"""Offline tests for explicit official-provider fact extraction and comparison."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from opportunity_agent.domain.assertions import (
    AssertionStatus,
    Evidence,
    EvidenceLocator,
    EvidenceLocatorKind,
    ExtractedAssertion,
    FieldAssertionAssessment,
)
from opportunity_agent.domain.official_verification.entities import OfficialFactComparisonStatus
from opportunity_agent.domain.official_verification.services import compare_official_page_facts
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.integrations.official_opportunity_fact_extractor import (
    OfficialOpportunityFactExtractor,
)
from opportunity_agent.integrations.official_opportunity_page_fetcher import OfficialPageSnapshot

AT = datetime(2026, 12, 24, 6, 0, tzinfo=UTC)


def page(
    text: str,
    *,
    links: tuple[tuple[str, str], ...] = (),
) -> OfficialPageSnapshot:
    return OfficialPageSnapshot(
        requested_url="https://provider.example/opportunity",
        final_url="https://provider.example/opportunity",
        status_code=200,
        content_type="text/html",
        fetched_at=AT,
        title="Research Fellowship 2027",
        description=None,
        visible_text=text,
        links=links,
        bytes_received=1024,
    )


def rss_assessment(field_path: str, *values: object) -> FieldAssertionAssessment:
    assertions = []
    source_item_id = new_entity_id()
    for value in values:
        quote = str(value)
        evidence = Evidence.capture(
            source_item_id=source_item_id,
            source_item_version=1,
            locator=EvidenceLocator(
                kind=EvidenceLocatorKind.TEXT_QUOTE,
                locator="description",
                quote=quote,
            ),
            observed_value=quote,
            at=AT,
        )
        assertions.append(
            ExtractedAssertion.create(
                source_item_id=source_item_id,
                source_item_version=1,
                field_path=field_path,
                value=value,
                status=AssertionStatus.EXPLICIT,
                evidence=(evidence,),
                confidence=Decimal("1"),
                analyzer_version="rss-test-v1",
                prompt_version="not_applicable",
                schema_version="test-v1",
                extracted_at=AT,
            )
        )
    status = AssertionStatus.CONFLICTING if len(assertions) > 1 else AssertionStatus.EXPLICIT
    return FieldAssertionAssessment(
        field_path=field_path, status=status, assertions=tuple(assertions)
    )


def test_extracts_only_explicitly_labelled_provider_facts() -> None:
    snapshot = page(
        "Organizer: Example Foundation. Application deadline: 15 March 2027. "
        "Eligible countries: Benin, Ghana, Nigeria. "
        "Eligibility: Applicants must be enrolled in an accredited university. "
        "Study level: Undergraduate and postgraduate. "
        "Funding: Full tuition and a monthly living stipend.",
        links=(
            ("Apply now", "https://apply.provider.example/form"),
            ("Learn more", "https://provider.example/about"),
        ),
    )

    assessments = OfficialOpportunityFactExtractor().extract(snapshot)
    by_path = {item.field_path: item for item in assessments}

    assert by_path["opportunity.organizer"].value == "Example Foundation"
    assert by_path["application.deadline"].value == date(2027, 3, 15)
    assert by_path["application.url"].value == "https://apply.provider.example/form"
    assert by_path["eligibility.countries"].value == "Benin, Ghana, Nigeria"
    assert (
        by_path["eligibility.description"].value
        == "Applicants must be enrolled in an accredited university"
    )
    assert by_path["opportunity.study_level"].value == "Undergraduate and postgraduate"
    assert by_path["funding.description"].value == "Full tuition and a monthly living stipend"
    assert all(item.status is AssertionStatus.EXPLICIT for item in assessments)
    fact = by_path["application.deadline"].facts[0]
    assert fact.source_url == snapshot.final_url
    assert "Application deadline" in fact.quote
    assert fact.observed_at == snapshot.fetched_at


def test_labelled_funding_preserves_decimal_amounts() -> None:
    result = OfficialOpportunityFactExtractor().extract(
        page("Funding: USD 5,000.50 per month for selected fellows.")
    )
    funding = next(item for item in result if item.field_path == "funding.description")
    assert funding.value == "USD 5,000.50 per month for selected fellows"


def test_unlabelled_facts_remain_missing() -> None:
    assessments = OfficialOpportunityFactExtractor().extract(
        page("Research Fellowship 2027. Applications are open to talented students worldwide.")
    )
    assert assessments
    assert all(item.status is AssertionStatus.MISSING for item in assessments)
    assert all(item.value is None and item.reason for item in assessments)


def test_multiple_distinct_deadlines_are_conflicting() -> None:
    result = OfficialOpportunityFactExtractor().extract(
        page("Application deadline: 15 March 2027 or 30 March 2027.")
    )
    deadline = next(item for item in result if item.field_path == "application.deadline")
    assert deadline.status is AssertionStatus.CONFLICTING
    assert {fact.value for fact in deadline.facts} == {date(2027, 3, 15), date(2027, 3, 30)}
    assert deadline.value is None


def test_unparseable_explicit_deadline_is_not_guessed() -> None:
    result = OfficialOpportunityFactExtractor().extract(
        page("Application deadline: 31 February 2027.")
    )
    deadline = next(item for item in result if item.field_path == "application.deadline")
    assert deadline.status is AssertionStatus.MISSING
    assert deadline.reason == "provider_date_unparseable"


def test_unparseable_secondary_deadline_suppresses_a_single_parsed_date() -> None:
    result = OfficialOpportunityFactExtractor().extract(
        page("Application deadline: 15 March 2027. Updated deadline: to be announced.")
    )
    deadline = next(item for item in result if item.field_path == "application.deadline")
    assert deadline.status is AssertionStatus.MISSING
    assert deadline.reason == "provider_date_unparseable"


def test_only_explicit_apply_links_are_candidate_application_urls() -> None:
    result = OfficialOpportunityFactExtractor().extract(
        page(
            "Research fellowship.",
            links=(
                ("Learn more", "https://provider.example/details"),
                ("Apply now", "https://apply.provider.example/form"),
                ("Application portal", "https://portal.provider.example/start"),
            ),
        )
    )
    application = next(item for item in result if item.field_path == "application.url")
    assert application.status is AssertionStatus.CONFLICTING
    assert application.value is None
    assert {fact.value for fact in application.facts} == {
        "https://apply.provider.example/form",
        "https://portal.provider.example/start",
    }


def test_fact_extraction_rejects_a_snapshot_with_an_unreviewed_final_url() -> None:
    snapshot = page("Organizer: Example Foundation.")
    redirected_snapshot = OfficialPageSnapshot(
        requested_url=snapshot.requested_url,
        final_url="https://other-provider.example/opportunity",
        status_code=snapshot.status_code,
        content_type=snapshot.content_type,
        fetched_at=snapshot.fetched_at,
        title=snapshot.title,
        description=snapshot.description,
        visible_text=snapshot.visible_text,
        links=snapshot.links,
        bytes_received=snapshot.bytes_received,
    )
    with pytest.raises(InvalidValueObject, match="final URL"):
        OfficialOpportunityFactExtractor().extract(redirected_snapshot)


def test_comparison_marks_exact_matches_without_certifying_whole_opportunity() -> None:
    rss = [
        rss_assessment("application.deadline", date(2027, 3, 15)),
        rss_assessment("opportunity.organizer", "Example Foundation"),
    ]
    official = OfficialOpportunityFactExtractor().extract(
        page("Organizer: Example Foundation. Application deadline: 15 March 2027.")
    )
    comparisons = compare_official_page_facts(rss, official)
    by_path = {item.field_path: item for item in comparisons}
    assert by_path["application.deadline"].status is OfficialFactComparisonStatus.MATCH
    assert by_path["opportunity.organizer"].status is OfficialFactComparisonStatus.MATCH
    assert not hasattr(by_path["application.deadline"], "verified")


def test_application_url_mismatch_requires_review() -> None:
    rss = [rss_assessment("application.url", "https://apply.provider.example/old-form")]
    official = OfficialOpportunityFactExtractor().extract(
        page(
            "Research fellowship.",
            links=(("Apply now", "https://apply.provider.example/new-form"),),
        )
    )
    result = compare_official_page_facts(rss, official)
    application = next(item for item in result if item.field_path == "application.url")
    assert application.status is OfficialFactComparisonStatus.REVIEW_REQUIRED


def test_deadline_mismatch_is_a_material_conflict() -> None:
    rss = [rss_assessment("application.deadline", date(2027, 3, 15))]
    official = OfficialOpportunityFactExtractor().extract(
        page("Application deadline: 30 March 2027.")
    )
    result = compare_official_page_facts(rss, official)
    deadline = next(item for item in result if item.field_path == "application.deadline")
    assert deadline.status is OfficialFactComparisonStatus.CONFLICT


def test_non_date_differences_require_review_not_automatic_rejection() -> None:
    rss = [rss_assessment("eligibility.description", "Applicants must be undergraduate students")]
    official = OfficialOpportunityFactExtractor().extract(
        page("Eligibility: Applicants must be enrolled at a recognized university.")
    )
    result = compare_official_page_facts(rss, official)
    eligibility = next(item for item in result if item.field_path == "eligibility.description")
    assert eligibility.status is OfficialFactComparisonStatus.REVIEW_REQUIRED


def test_missing_and_conflicting_evidence_never_becomes_a_match() -> None:
    rss = [rss_assessment("application.deadline", date(2027, 3, 15), date(2027, 3, 16))]
    official = OfficialOpportunityFactExtractor().extract(page("Research fellowship."))
    comparisons = compare_official_page_facts(rss, official)
    deadline = next(item for item in comparisons if item.field_path == "application.deadline")
    assert deadline.status is OfficialFactComparisonStatus.REVIEW_REQUIRED

    missing_rss = [
        FieldAssertionAssessment(
            field_path="application.deadline",
            status=AssertionStatus.MISSING,
            reason="not_in_feed",
        )
    ]
    missing_result = compare_official_page_facts(missing_rss, official)
    missing_deadline = next(
        item for item in missing_result if item.field_path == "application.deadline"
    )
    assert missing_deadline.status is OfficialFactComparisonStatus.UNAVAILABLE


def test_invalid_or_non_https_application_links_are_not_selected() -> None:
    result = OfficialOpportunityFactExtractor().extract(
        page(
            "Research fellowship.",
            links=(("Apply now", "http://apply.provider.example/form"),),
        )
    )
    application = next(item for item in result if item.field_path == "application.url")
    assert application.status is AssertionStatus.MISSING


def test_duplicate_assessment_paths_are_rejected_by_comparator() -> None:
    first = rss_assessment("application.deadline", date(2027, 3, 15))
    second = rss_assessment("application.deadline", date(2027, 3, 16))
    official = OfficialOpportunityFactExtractor().extract(
        page("Application deadline: 15 March 2027.")
    )
    with pytest.raises(ValueError, match="Duplicate"):
        compare_official_page_facts([first, second], official)
