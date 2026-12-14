"""Auditable observation tying one extracted value to a source publication."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.assertions.value_objects.evidence_locator import EvidenceLocator
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id


@dataclass(frozen=True, slots=True)
class Evidence:
    """One captured source observation; it does not itself declare truth."""

    evidence_id: EntityId
    source_item_id: EntityId
    locator: EvidenceLocator
    observed_value: str
    captured_at: datetime

    def __post_init__(self) -> None:
        normalized_value = self.observed_value.strip()
        if not normalized_value:
            raise InvalidValueObject("Observed evidence value must not be blank.")
        object.__setattr__(self, "observed_value", normalized_value)
        if self.captured_at.tzinfo is None or self.captured_at.utcoffset() is None:
            raise InvalidValueObject("Evidence capture timestamp must be timezone-aware.")

    @classmethod
    def capture(
        cls,
        *,
        source_item_id: EntityId,
        locator: EvidenceLocator,
        observed_value: str,
        at: datetime,
    ) -> Evidence:
        """Create a new immutable evidence record at the time it was observed."""
        return cls(
            evidence_id=new_entity_id(),
            source_item_id=source_item_id,
            locator=locator,
            observed_value=observed_value,
            captured_at=at,
        )
