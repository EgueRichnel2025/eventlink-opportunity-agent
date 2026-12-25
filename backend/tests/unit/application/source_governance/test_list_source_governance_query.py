"""Validation tests for the source governance listing query."""

import pytest

from opportunity_agent.application.contracts.queries.list_source_governance import (
    ListSourceGovernanceQuery,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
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
