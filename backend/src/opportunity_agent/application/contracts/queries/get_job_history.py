"""Validated query for one job and its ordered execution timeline."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class GetJobHistoryQuery:
    """Read one job projection and one bounded page of its immutable events."""

    job_id: EntityId
    event_limit: int = 100
    event_offset: int = 0

    def __post_init__(self) -> None:
        if type(self.event_limit) is not int or not 1 <= self.event_limit <= 200:
            raise ValueError("Job event page size must be between 1 and 200.")
        if type(self.event_offset) is not int or not 0 <= self.event_offset <= 10_000:
            raise ValueError("Job event offset must be between 0 and 10000.")


__all__ = ["GetJobHistoryQuery"]
