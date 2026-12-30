"""Application results for owner-authorized operational job history reads."""

from dataclasses import dataclass

from opportunity_agent.application.contracts.job_history import (
    JobExecutionEvent,
    JobRunRecord,
)


@dataclass(frozen=True, slots=True)
class ListJobHistoryResult:
    """Stable page of current job summaries and their matching total count."""

    jobs: tuple[JobRunRecord, ...]
    total_count: int
    limit: int
    offset: int

    def __post_init__(self) -> None:
        if self.total_count < 0:
            raise ValueError("Job history total count cannot be negative.")
        if self.limit < 1 or self.offset < 0 or len(self.jobs) > self.limit:
            raise ValueError("Job history pagination result is invalid.")


@dataclass(frozen=True, slots=True)
class GetJobHistoryResult:
    """Current job projection with one ascending page of immutable events."""

    job: JobRunRecord
    events: tuple[JobExecutionEvent, ...]
    event_limit: int
    event_offset: int

    def __post_init__(self) -> None:
        if self.event_limit < 1 or self.event_offset < 0 or len(self.events) > self.event_limit:
            raise ValueError("Job event pagination result is invalid.")
        if any(event.job_id != self.job.job_id for event in self.events):
            raise ValueError("Job history detail contains an event from another job.")


__all__ = ["GetJobHistoryResult", "ListJobHistoryResult"]
