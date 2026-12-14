"""Validated ranges for calendar dates and timezone-aware instants."""

from dataclasses import dataclass
from datetime import date, datetime

from opportunity_agent.domain.shared.errors import InvalidValueObject

TemporalPoint = date | datetime


def _require_aware(value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject("Datetime range endpoints and comparisons must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class DateRange:
    """An ordered range; boundary inclusivity is supplied by source-specific rules.

    Endpoints must both be dates or both be datetimes. Datetimes must carry
    timezone information. An absent endpoint represents an open interval.
    This value object does not assume whether a source deadline is inclusive.
    """

    start: TemporalPoint | None = None
    end: TemporalPoint | None = None

    def __post_init__(self) -> None:
        if self.start is None and self.end is None:
            raise InvalidValueObject("A date range must have at least one endpoint.")
        if self.start is not None and isinstance(self.start, datetime):
            _require_aware(self.start)
        if self.end is not None and isinstance(self.end, datetime):
            _require_aware(self.end)
        if self.start is not None and self.end is not None:
            if type(self.start) is not type(self.end):
                raise InvalidValueObject("Date range endpoints must use the same temporal type.")
            if self.start > self.end:
                raise InvalidValueObject("Date range start must not be after its end.")

    def contains(
        self,
        value: TemporalPoint,
        *,
        include_start: bool,
        include_end: bool,
    ) -> bool:
        """Check membership using explicit boundary rules from the source."""
        if isinstance(value, datetime):
            _require_aware(value)
        if self.start is not None and type(value) is not type(self.start):
            raise InvalidValueObject("Compared value must use the range endpoint type.")
        if self.end is not None and type(value) is not type(self.end):
            raise InvalidValueObject("Compared value must use the range endpoint type.")

        lower_ok = self.start is None or (
            value >= self.start if include_start else value > self.start
        )
        upper_ok = self.end is None or (value <= self.end if include_end else value < self.end)
        return lower_ok and upper_ok
