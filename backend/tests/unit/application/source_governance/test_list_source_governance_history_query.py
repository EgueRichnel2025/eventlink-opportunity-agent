"""Validation tests for source governance history pagination."""

import pytest

from opportunity_agent.application.contracts.queries.list_source_governance_history import (
    ListSourceGovernanceHistoryQuery,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id


@pytest.mark.parametrize("limit", [0, -1, 101, True, 1.5])
def test_history_query_rejects_invalid_limits(limit: object) -> None:
    with pytest.raises(ValueError, match="page size"):
        ListSourceGovernanceHistoryQuery(
            source_id=new_entity_id(),
            limit=limit,  # type: ignore[arg-type]
        )


@pytest.mark.parametrize("offset", [-1, 1_001, True, 1.5])
def test_history_query_rejects_invalid_offsets(offset: object) -> None:
    with pytest.raises(ValueError, match="offset"):
        ListSourceGovernanceHistoryQuery(
            source_id=new_entity_id(),
            offset=offset,  # type: ignore[arg-type]
        )
