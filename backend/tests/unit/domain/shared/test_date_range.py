"""Tests for date range value objects and explicit source boundary rules."""

from datetime import UTC, date, datetime

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.value_objects.date_range import DateRange


def test_calendar_date_range_uses_explicit_inclusive_boundaries() -> None:
    interval = DateRange(date(2026, 1, 1), date(2026, 1, 31))

    assert interval.contains(date(2026, 1, 1), include_start=True, include_end=True)
    assert interval.contains(date(2026, 1, 31), include_start=True, include_end=True)
    assert not interval.contains(date(2026, 1, 1), include_start=False, include_end=True)
    assert not interval.contains(date(2026, 1, 31), include_start=True, include_end=False)


def test_open_ended_range_is_supported() -> None:
    interval = DateRange(start=date(2026, 1, 1))

    assert interval.contains(date(2030, 1, 1), include_start=True, include_end=False)


def test_datetime_endpoints_must_always_be_timezone_aware() -> None:
    with pytest.raises(InvalidValueObject):
        DateRange(start=datetime(2026, 1, 1))
    with pytest.raises(InvalidValueObject):
        DateRange(datetime(2026, 1, 1), datetime(2026, 1, 2, tzinfo=UTC))


def test_datetime_range_compares_instants() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    end = datetime(2026, 1, 2, tzinfo=UTC)

    assert DateRange(start, end).contains(
        datetime(2026, 1, 1, 12, tzinfo=UTC),
        include_start=True,
        include_end=False,
    )


def test_reversed_empty_or_mixed_ranges_are_rejected() -> None:
    with pytest.raises(InvalidValueObject):
        DateRange(date(2026, 2, 1), date(2026, 1, 1))
    with pytest.raises(InvalidValueObject):
        DateRange()
    with pytest.raises(InvalidValueObject):
        DateRange(date(2026, 1, 1), datetime(2026, 1, 2, tzinfo=UTC))


def test_open_end_date_range_contains_valid_date() -> None:
    interval = DateRange(end=date(2026, 12, 31))

    assert interval.contains(date(2026, 12, 1), include_start=False, include_end=True)
