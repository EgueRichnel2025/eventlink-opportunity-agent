"""A lightweight geographic location that preserves supplied precision."""

import re
from dataclasses import dataclass
from math import isfinite

from opportunity_agent.domain.shared.errors import InvalidValueObject

_COUNTRY_CODE = re.compile(r"^[A-Z]{2}$")


def _optional_text(value: str | None, field: str) -> str | None:
    if value is None:
        return None
    normalized = value.strip()
    if not normalized:
        raise InvalidValueObject(f"{field} must not be blank when supplied.")
    return normalized


def _validate_coordinate(value: float, field: str, minimum: float, maximum: float) -> None:
    if isinstance(value, bool):
        raise InvalidValueObject(f"{field} must be a finite numeric coordinate.")
    if not isfinite(value) or not minimum <= value <= maximum:
        raise InvalidValueObject(f"{field} must be between {minimum} and {maximum} degrees.")


@dataclass(frozen=True, slots=True)
class Location:
    """A location with optional country, locality, and coordinate details.

    This object does not geocode names, infer countries, or assert that a
    coordinate corresponds to a supplied place name.
    """

    country_code: str | None = None
    administrative_area: str | None = None
    locality: str | None = None
    place_name: str | None = None
    latitude: float | None = None
    longitude: float | None = None

    def __post_init__(self) -> None:
        if self.country_code is not None:
            country = self.country_code.strip().upper()
            if not _COUNTRY_CODE.fullmatch(country):
                raise InvalidValueObject("Country code must have ISO 3166-1 alpha-2 shape.")
            object.__setattr__(self, "country_code", country)

        for field in ("administrative_area", "locality", "place_name"):
            object.__setattr__(self, field, _optional_text(getattr(self, field), field))

        if (self.latitude is None) != (self.longitude is None):
            raise InvalidValueObject("Latitude and longitude must be supplied together.")
        if self.latitude is not None and self.longitude is not None:
            _validate_coordinate(self.latitude, "latitude", -90, 90)
            _validate_coordinate(self.longitude, "longitude", -180, 180)

        if not any(
            value is not None
            for value in (
                self.country_code,
                self.administrative_area,
                self.locality,
                self.place_name,
                self.latitude,
            )
        ):
            raise InvalidValueObject("A location must contain at least one geographic detail.")
