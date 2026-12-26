"""Counters for one bounded pass over evidence-ready match-resolution cases."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReevaluateReadyMatchResolutionCasesResult:
    """Summarize attempts, durable outcomes, and cases safely left ready."""

    ready_case_count: int
    processed_case_count: int
    resolved_case_count: int
    superseded_case_count: int
    waiting_case_count: int
    blocked_decision_count: int
    ambiguous_source_case_count: int

    def __post_init__(self) -> None:
        values = (
            self.ready_case_count,
            self.processed_case_count,
            self.resolved_case_count,
            self.superseded_case_count,
            self.waiting_case_count,
            self.blocked_decision_count,
            self.ambiguous_source_case_count,
        )
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("Resolution re-evaluation counts must be non-negative integers.")
        if self.processed_case_count > self.ready_case_count:
            raise ValueError("Processed resolution cases cannot exceed the ready page size.")


__all__ = ["ReevaluateReadyMatchResolutionCasesResult"]
