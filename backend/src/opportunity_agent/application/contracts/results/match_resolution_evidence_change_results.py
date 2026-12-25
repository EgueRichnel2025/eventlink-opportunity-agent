"""Result of atomically consuming source-evidence changes and waking resolution cases."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProcessMatchResolutionEvidenceChangesResult:
    """Counts the durable events consumed and waiting cases made ready."""

    processed_event_count: int
    woken_case_count: int

    def __post_init__(self) -> None:
        if self.processed_event_count < 0 or self.woken_case_count < 0:
            raise ValueError("Evidence change processing counts cannot be negative.")


__all__ = ["ProcessMatchResolutionEvidenceChangesResult"]
