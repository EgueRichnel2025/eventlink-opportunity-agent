"""Tests for geographic location value objects."""

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.value_objects.location import Location


def test_location_normalizes_country_and_whitespace() -> None:
    location = Location(country_code=" bj ", locality=" Abomey ")

    assert location.country_code == "BJ"
    assert location.locality == "Abomey"


def test_location_accepts_coordinates_without_inference() -> None:
    location = Location(latitude=7.18, longitude=1.99)

    assert location.latitude == 7.18
    assert location.longitude == 1.99


def test_location_rejects_partial_or_out_of_range_coordinates() -> None:
    with pytest.raises(InvalidValueObject):
        Location(latitude=7.0)
    with pytest.raises(InvalidValueObject):
        Location(latitude=91.0, longitude=0.0)
    with pytest.raises(InvalidValueObject):
        Location(latitude=float("nan"), longitude=0.0)
    with pytest.raises(InvalidValueObject):
        Location(latitude=True, longitude=0.0)  # type: ignore[arg-type]


def test_location_rejects_blank_and_empty_values() -> None:
    with pytest.raises(InvalidValueObject):
        Location(locality="  ")
    with pytest.raises(InvalidValueObject):
        Location()


def test_location_rejects_invalid_country_and_longitude() -> None:
    with pytest.raises(InvalidValueObject):
        Location(country_code="BEN")
    with pytest.raises(InvalidValueObject):
        Location(longitude=181.0, latitude=0.0)
