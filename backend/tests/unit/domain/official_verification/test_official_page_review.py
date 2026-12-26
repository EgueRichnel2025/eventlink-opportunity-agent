"""Domain invariants for official-provider page facts and comparisons."""

from datetime import UTC, date, datetime

import pytest

from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.official_verification.entities import (
    OfficialFactComparisonStatus,
    OfficialPageFact,
    OfficialPageFactAssessment,
    OfficialPageFactComparison,
    OfficialPageSnapshot,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject

AT = datetime(2026, 12, 24, 7, 0, tzinfo=UTC)


def fact(value: str | date, *, field_path: str = "application.deadline") -> OfficialPageFact:
    return OfficialPageFact(
        field_path=field_path,
        value=value,
        quote=f"Application deadline: {value}",
        source_url="https://provider.example/opportunity",
        observed_at=AT,
        locator="body_text",
    )


def test_snapshot_normalizes_links_and_requires_https_page_urls() -> None:
    snapshot = OfficialPageSnapshot(
        requested_url="https://PROVIDER.example/opportunity",
        final_url="https://provider.example/opportunity",
        status_code=200,
        content_type="Text/HTML",
        fetched_at=AT,
        title=None,
        description=None,
        visible_text="",
        links=((" Apply ", "https://apply.provider.example/form"),),
        bytes_received=0,
    )
    assert snapshot.requested_url == snapshot.final_url
    assert snapshot.content_type == "text/html"
    assert snapshot.links == (("Apply", "https://apply.provider.example/form"),)

    with pytest.raises(InvalidValueObject, match="HTTPS"):
        OfficialPageSnapshot(
            requested_url="http://provider.example/opportunity",
            final_url="http://provider.example/opportunity",
            status_code=200,
            content_type="text/html",
            fetched_at=AT,
            title=None,
            description=None,
            visible_text="",
            links=(),
            bytes_received=0,
        )


def test_missing_fact_assessment_cannot_contain_facts() -> None:
    with pytest.raises(InvalidValueObject, match="reason only"):
        OfficialPageFactAssessment(
            field_path="application.deadline",
            status=AssertionStatus.MISSING,
            facts=(fact(date(2027, 3, 15)),),
            reason="not found",
        )


def test_explicit_fact_assessment_requires_exactly_one_distinct_value() -> None:
    with pytest.raises(InvalidValueObject, match="one distinct value"):
        OfficialPageFactAssessment(
            field_path="application.deadline",
            status=AssertionStatus.EXPLICIT,
        )


def test_conflicting_fact_assessment_requires_distinct_values() -> None:
    with pytest.raises(InvalidValueObject, match="distinct values"):
        OfficialPageFactAssessment(
            field_path="application.deadline",
            status=AssertionStatus.CONFLICTING,
            facts=(fact(date(2027, 3, 15)), fact(date(2027, 3, 15))),
        )


def test_fact_quote_and_source_url_are_required_and_https() -> None:
    with pytest.raises(InvalidValueObject, match="HTTPS"):
        OfficialPageFact(
            field_path="application.deadline",
            value=date(2027, 3, 15),
            quote="Application deadline: 15 March 2027",
            source_url="http://provider.example/opportunity",
            observed_at=AT,
            locator="body_text",
        )


def test_comparison_requires_a_known_status_and_reason() -> None:
    with pytest.raises(InvalidValueObject, match="reason"):
        OfficialPageFactComparison(
            field_path="application.deadline",
            status=OfficialFactComparisonStatus.MATCH,
            rss_value=date(2027, 3, 15),
            official_value=date(2027, 3, 15),
            reason=" ",
        )
