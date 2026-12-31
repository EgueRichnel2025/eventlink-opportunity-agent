"""Conservative field-level comparison of RSS and official-page assertions."""

from collections.abc import Sequence
from datetime import date

from opportunity_agent.domain.assertions import AssertionStatus, FieldAssertionAssessment
from opportunity_agent.domain.assertions.entities.extracted_assertion import AssertionValue
from opportunity_agent.domain.official_verification.entities import (
    OfficialFactComparisonStatus,
    OfficialPageFactAssessment,
    OfficialPageFactComparison,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    canonicalize_http_url,
)


def _normalized_text(value: str) -> str:
    return " ".join(
        "".join(character if character.isalnum() else " " for character in value.casefold()).split()
    )


def _values_match(
    field_path: str,
    rss_value: AssertionValue | None,
    official_value: str | date | None,
) -> bool:
    if rss_value is None or official_value is None:
        return False
    if type(rss_value) is date or type(official_value) is date:
        return (
            type(rss_value) is date and type(official_value) is date and rss_value == official_value
        )
    if type(rss_value) is not str or type(official_value) is not str:
        return False
    if field_path == "application.url":
        try:
            return canonicalize_http_url(rss_value) == canonicalize_http_url(official_value)
        except InvalidValueObject:
            return False
    return _normalized_text(rss_value) == _normalized_text(official_value)


def _unique_assessments[AssessmentT: (FieldAssertionAssessment, OfficialPageFactAssessment)](
    items: Sequence[AssessmentT], source_name: str
) -> dict[str, AssessmentT]:
    result: dict[str, AssessmentT] = {}
    for item in items:
        if item.field_path in result:
            raise ValueError(f"Duplicate {source_name} assessment for field {item.field_path}.")
        result[item.field_path] = item
    return result


_RSS_COMPARABLE_OFFICIAL_FIELDS = frozenset(
    {
        "opportunity.organizer",
        "application.deadline",
        "application.url",
        "eligibility.countries",
        "eligibility.description",
        "opportunity.study_level",
        "funding.description",
    }
)


def compare_official_page_facts(
    rss_assessments: Sequence[FieldAssertionAssessment],
    official_assessments: Sequence[OfficialPageFactAssessment],
) -> tuple[OfficialPageFactComparison, ...]:
    """Compare overlapping facts; missing/conflicting data can never become a match."""
    rss_by_path = _unique_assessments(rss_assessments, "RSS")
    official_by_path = _unique_assessments(official_assessments, "official-page")
    results: list[OfficialPageFactComparison] = []
    for field_path in sorted(set(rss_by_path) | set(official_by_path)):
        # The RSS normalizer currently supplies only this field allowlist. Extra
        # official-page facts are returned to Akin, not compared against absent RSS data.
        if field_path not in _RSS_COMPARABLE_OFFICIAL_FIELDS:
            continue
        rss = rss_by_path.get(field_path)
        official = official_by_path.get(field_path)
        if rss is None or official is None:
            status = OfficialFactComparisonStatus.UNAVAILABLE
            reason = "one_source_does_not_expose_this_field"
        elif (
            rss.status is AssertionStatus.CONFLICTING
            or official.status is AssertionStatus.CONFLICTING
            or rss.status is AssertionStatus.INFERRED
        ):
            status = OfficialFactComparisonStatus.REVIEW_REQUIRED
            reason = "one_source_contains_conflicting_or_non_explicit_values"
        elif rss.status is AssertionStatus.MISSING or official.status is AssertionStatus.MISSING:
            status = OfficialFactComparisonStatus.UNAVAILABLE
            reason = "one_source_has_no_explicit_value"
        else:
            rss_value = rss.value
            official_value = official.value
            if _values_match(field_path, rss_value, official_value):
                status = OfficialFactComparisonStatus.MATCH
                reason = "normalized_explicit_values_match"
            elif field_path == "application.deadline":
                status = OfficialFactComparisonStatus.CONFLICT
                reason = "explicit_application_deadlines_differ"
            else:
                status = OfficialFactComparisonStatus.REVIEW_REQUIRED
                reason = "explicit_values_differ_and_require_human_review"
        results.append(
            OfficialPageFactComparison(
                field_path=field_path,
                status=status,
                rss_value=rss.value if rss is not None else None,
                official_value=official.value if official is not None else None,
                reason=reason,
            )
        )
    return tuple(results)
