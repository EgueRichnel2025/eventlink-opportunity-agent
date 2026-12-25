"""Command to atomically consume durable source-evidence change notifications."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ProcessMatchResolutionEvidenceChangesCommand:
    """Process one bounded set of pending evidence-change events."""

    limit: int = 50
    processed_at: datetime | None = None

    def __post_init__(self) -> None:
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError("Evidence change processing limit must be between 1 and 100.")
        if self.processed_at is not None and (
            self.processed_at.tzinfo is None or self.processed_at.utcoffset() is None
        ):
            raise ValueError("Evidence change processing timestamp must be timezone-aware.")


__all__ = ["ProcessMatchResolutionEvidenceChangesCommand"]
