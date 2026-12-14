"""Version-bound observations that support extracted field assertions."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.assertions.value_objects.evidence_locator import EvidenceLocator
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id


def _require_aware(value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject("Evidence capture timestamp must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class Evidence:
    """One immutable observation tied to an exact source item content version."""

    evidence_id: EntityId
    source_item_id: EntityId
    source_item_version: int
    locator: EvidenceLocator
    observed_value: str
    captured_at: datetime

    def __post_init__(self) -> None:
        if type(self.source_item_version) is not int or self.source_item_version < 1:
            raise InvalidValueObject("Evidence source item version must be a positive integer.")
        if type(self.locator) is not EvidenceLocator:
            raise InvalidValueObject("Evidence must include a valid source locator.")
        normalized_value = self.observed_value.strip()
        if not normalized_value:
            raise InvalidValueObject("Observed evidence value must not be blank.")
        object.__setattr__(self, "observed_value", normalized_value)
        _require_aware(self.captured_at)

    @classmethod
    def capture(
        cls,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        locator: EvidenceLocator,
        observed_value: str,
        at: datetime,
    ) -> Evidence:
        """Capture a new source observation at the time it was inspected."""
        return cls(
            evidence_id=new_entity_id(),
            source_item_id=source_item_id,
            source_item_version=source_item_version,
            locator=locator,
            observed_value=observed_value,
            captured_at=at,
        )
