"""Validation tests for the source governance listing query."""

import pytest

from opportunity_agent.application.contracts.queries.list_source_governance import (
    ListSourceGovernanceQuery,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
)


@pytest.mark.parametrize("limit", [0, -1, 101, True, 1.5])
def test_query_rejects_invalid_limits(limit: object) -> None:
    with pytest.raises(ValueError, match="page size"):
        ListSourceGovernanceQuery(limit=limit)  # type: ignore[arg-type]


@pytest.mark.parametrize("offset", [-1, 10_001, True, 1.5])
def test_query_rejects_invalid_offsets(offset: object) -> None:
    with pytest.raises(ValueError, match="offset"):
        ListSourceGovernanceQuery(offset=offset)  # type: ignore[arg-type]


def test_query_accepts_optional_status_and_pagination() -> None:
    query = ListSourceGovernanceQuery(
        limit=25,
        offset=50,
        status=GovernanceStatus.REVIEW_REQUIRED,
    )

    assert query.limit == 25
    assert query.offset == 50
    assert query.status is GovernanceStatus.REVIEW_REQUIRED


def test_query_rejects_untyped_status() -> None:
    with pytest.raises(ValueError, match="declared governance status"):
        ListSourceGovernanceQuery(status="APPROVED")  # type: ignore[arg-type]


def test_query_normalizes_search_text() -> None:
    query = ListSourceGovernanceQuery(search="  Opportunity Desk  ")

    assert query.search == "Opportunity Desk"


def test_query_treats_blank_search_as_no_filter() -> None:
    query = ListSourceGovernanceQuery(search="   ")

    assert query.search is None


def test_query_rejects_search_longer_than_120_characters() -> None:
    with pytest.raises(ValueError, match="must not exceed 120"):
        ListSourceGovernanceQuery(search="x" * 121)


def test_query_rejects_naive_review_cutoff() -> None:
    from datetime import datetime

    with pytest.raises(ValueError, match="timezone-aware"):
        ListSourceGovernanceQuery(review_due_before=datetime(2027, 1, 1))


def test_query_accepts_aware_review_cutoff_and_search() -> None:
    from datetime import UTC, datetime

    cutoff = datetime(2027, 1, 1, tzinfo=UTC)
    query = ListSourceGovernanceQuery(
        search="  Opportunity Desk  ",
        review_due_before=cutoff,
    )

    assert query.search == "Opportunity Desk"
    assert query.review_due_before is cutoff


def test_query_accepts_operational_status_independently_from_governance_status() -> None:
    query = ListSourceGovernanceQuery(
        status=GovernanceStatus.REVIEW_REQUIRED,
        operational_status=OperationalStatus.DEGRADED,
    )

    assert query.status is GovernanceStatus.REVIEW_REQUIRED
    assert query.operational_status is OperationalStatus.DEGRADED


def test_query_rejects_untyped_operational_status() -> None:
    with pytest.raises(ValueError, match="declared operational status"):
        ListSourceGovernanceQuery(operational_status="DEGRADED")  # type: ignore[arg-type]


def test_query_rejects_naive_operational_observation_cutoff() -> None:
    from datetime import datetime

    with pytest.raises(ValueError, match="observation cutoff must be timezone-aware"):
        ListSourceGovernanceQuery(operational_observed_before=datetime(2026, 12, 25))


def test_query_accepts_aware_operational_observation_cutoff() -> None:
    from datetime import UTC, datetime

    cutoff = datetime(2026, 12, 25, tzinfo=UTC)
    query = ListSourceGovernanceQuery(operational_observed_before=cutoff)

    assert query.operational_observed_before is cutoff
