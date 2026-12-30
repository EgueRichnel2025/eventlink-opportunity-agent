"""Validated, owner-only query for the operational job history."""

from dataclasses import dataclass

from opportunity_agent.application.contracts.job_history import JobStatus


@dataclass(frozen=True, slots=True)
class ListJobHistoryQuery:
    """Newest-first page of operational job summaries."""

    limit: int = 50
    offset: int = 0
    status: JobStatus | None = None
    job_type: str | None = None

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Job history page size must be between 1 and 100.")
        if type(self.offset) is not int or not 0 <= self.offset <= 10_000:
            raise ValueError("Job history offset must be between 0 and 10000.")
        if self.status is not None and type(self.status) is not JobStatus:
            raise ValueError("Job history status must be a declared execution status.")
        if self.job_type is not None:
            normalized = self.job_type.strip()
            if not normalized or len(normalized) > 120:
                raise ValueError(
                    "Job history type filter must be non-empty and at most 120 characters."
                )
            object.__setattr__(self, "job_type", normalized)


__all__ = ["ListJobHistoryQuery"]
