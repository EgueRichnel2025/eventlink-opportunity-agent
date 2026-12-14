"""One retrieval observation linked to the exact source-item content version."""

from dataclasses import dataclass

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance


@dataclass(frozen=True, slots=True)
class SourceItemObservation:
    """One acquisition event; unchanged content adds an observation, not a version."""

    observation_id: EntityId
    source_item_id: EntityId
    source_item_version: int
    provenance: SourceProvenance

    def __post_init__(self) -> None:
        if type(self.source_item_version) is not int or self.source_item_version < 1:
            raise InvalidValueObject("Source item observation version must be a positive integer.")

    @classmethod
    def create(
        cls,
        *,
        source_item: SourceItem,
        provenance: SourceProvenance,
    ) -> SourceItemObservation:
        """Create an acquisition record for the exact publication version fetched."""
        if provenance.source_id != source_item.identity.source_id:
            raise InvariantViolation(
                "SOURCE_OBSERVATION_PROVENANCE_MISMATCH",
                "An acquisition observation must refer to the same source as its publication.",
            )
        return cls(
            observation_id=new_entity_id(),
            source_item_id=source_item.source_item_id,
            source_item_version=source_item.version,
            provenance=provenance,
        )
