"""Tests for monotonic canonical opportunity versions."""

import pytest

from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject


def test_version_increments_exactly_once() -> None:
    assert OpportunityVersion(1).next() == OpportunityVersion(2)


@pytest.mark.parametrize("value", [0, -1, True, 1.5])
def test_version_rejects_non_positive_or_non_integer_values(value: object) -> None:
    with pytest.raises(InvalidValueObject):
        OpportunityVersion(value)  # type: ignore[arg-type]
