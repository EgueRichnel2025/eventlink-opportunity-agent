"""Bounded retry policy for autonomous identity-evidence acquisition."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from opportunity_agent.domain.shared.errors import InvalidValueObject


@dataclass(frozen=True, slots=True)
class MatchResolutionAcquisitionBudget:
    """Hard limits for one identity case, one source, and a rolling time window."""

    max_attempts_per_case: int = 12
    max_attempts_per_source: int = 4
    max_attempts_per_source_per_window: int = 4
    window_seconds: int = 86_400
    attempt_lease_seconds: int = 300
    retry_delays_seconds: tuple[int, ...] = (60, 300, 1_800)

    def __post_init__(self) -> None:
        for field in (
            "max_attempts_per_case",
            "max_attempts_per_source",
            "max_attempts_per_source_per_window",
            "window_seconds",
            "attempt_lease_seconds",
        ):
            value = getattr(self, field)
            if type(value) is not int or value < 1:
                raise InvalidValueObject(f"Acquisition budget {field} must be positive.")
        delays = tuple(self.retry_delays_seconds)
        if any(type(delay) is not int or delay < 1 for delay in delays):
            raise InvalidValueObject("Acquisition retry delays must be positive integers.")
        required_retry_count = self.max_attempts_per_source - 1
        if len(delays) < required_retry_count:
            raise InvalidValueObject(
                "Acquisition retry delays must cover every permitted retry after the first attempt."
            )
        object.__setattr__(self, "retry_delays_seconds", delays)

    def permits_attempt(
        self,
        *,
        case_attempt_count: int,
        source_attempt_count: int,
        source_attempts_in_window: int,
    ) -> bool:
        """Return false once any independent case/source/time budget is exhausted."""
        counts = (case_attempt_count, source_attempt_count, source_attempts_in_window)
        if any(type(count) is not int or count < 0 for count in counts):
            raise InvalidValueObject("Acquisition attempt counters must be non-negative integers.")
        return (
            case_attempt_count < self.max_attempts_per_case
            and source_attempt_count < self.max_attempts_per_source
            and source_attempts_in_window < self.max_attempts_per_source_per_window
        )

    def retry_at(self, *, failed_attempt_number: int, at: datetime) -> datetime | None:
        """Return a bounded exponential retry time, or None after the source budget."""
        if type(failed_attempt_number) is not int or failed_attempt_number < 1:
            raise InvalidValueObject("Failed acquisition attempt number must be positive.")
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("Acquisition retry time must be timezone-aware.")
        if failed_attempt_number >= self.max_attempts_per_source:
            return None
        delay = self.retry_delays_seconds[failed_attempt_number - 1]
        return at + timedelta(seconds=delay)

    @property
    def window(self) -> timedelta:
        """Rolling time window used to enforce the per-source rate budget."""
        return timedelta(seconds=self.window_seconds)


__all__ = ["MatchResolutionAcquisitionBudget"]
