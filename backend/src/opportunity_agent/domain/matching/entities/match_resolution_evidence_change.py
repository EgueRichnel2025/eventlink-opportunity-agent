"""Immutable notification that a new assertion batch changed source evidence."""

from dataclasses import dataclass, replace
from datetime import datetime

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id


def _require_aware(value: datetime, field: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject(f"{field} must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class MatchResolutionEvidenceChange:
    """One source-version/extractor batch awaiting case wake-up processing."""

    event_id: EntityId
    source_item_id: EntityId
    source_item_version: int
    analyzer_version: str
    prompt_version: str
    schema_version: str
    occurred_at: datetime
    processed_at: datetime | None = None

    def __post_init__(self) -> None:
        if type(self.source_item_version) is not int or self.source_item_version < 1:
            raise InvalidValueObject("Evidence change source-item version must be positive.")
        for field in ("analyzer_version", "prompt_version", "schema_version"):
            value = getattr(self, field).strip()
            if not value or len(value) > 128:
                raise InvalidValueObject(
                    f"Evidence change {field} must contain 1 to 128 characters."
                )
            object.__setattr__(self, field, value)
        _require_aware(self.occurred_at, "occurred_at")
        if self.processed_at is not None:
            _require_aware(self.processed_at, "processed_at")
            if self.processed_at < self.occurred_at:
                raise InvalidValueObject("Evidence change processing cannot precede its creation.")

    @classmethod
    def create(
        cls,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
        occurred_at: datetime,
    ) -> MatchResolutionEvidenceChange:
        """Create one durable event for a newly persisted assertion batch."""
        return cls(
            event_id=new_entity_id(),
            source_item_id=source_item_id,
            source_item_version=source_item_version,
            analyzer_version=analyzer_version,
            prompt_version=prompt_version,
            schema_version=schema_version,
            occurred_at=occurred_at,
        )

    def mark_processed(self, *, at: datetime) -> MatchResolutionEvidenceChange:
        """Return the event with its successful transactional processing timestamp."""
        _require_aware(at, "processed_at")
        if at < self.occurred_at:
            raise InvalidValueObject("Evidence change cannot be processed before it occurred.")
        if self.processed_at is not None:
            return self
        return replace(self, processed_at=at)


__all__ = ["MatchResolutionEvidenceChange"]
