"""Validated lookup and audit pagination for one match-resolution case."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class GetMatchResolutionCaseDetailQuery:
    """Fetch one exact case with a bounded page of immutable lifecycle revisions."""

    case_id: EntityId
    history_limit: int = 100
    history_offset: int = 0
    attempt_limit: int = 100
    attempt_offset: int = 0

    def __post_init__(self) -> None:
        if type(self.history_limit) is not int or not 1 <= self.history_limit <= 100:
            raise ValueError("Resolution case history page size must be between 1 and 100.")
        if type(self.history_offset) is not int or not 0 <= self.history_offset <= 10_000:
            raise ValueError("Resolution case history offset must be between 0 and 10000.")
        if type(self.attempt_limit) is not int or not 1 <= self.attempt_limit <= 100:
            raise ValueError("Resolution case acquisition page size must be between 1 and 100.")
        if type(self.attempt_offset) is not int or not 0 <= self.attempt_offset <= 10_000:
            raise ValueError("Resolution case acquisition offset must be between 0 and 10000.")


__all__ = ["GetMatchResolutionCaseDetailQuery"]
