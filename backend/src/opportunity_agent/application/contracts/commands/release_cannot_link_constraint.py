"""Input contract for a controlled human re-evaluation of an active pair constraint."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.matching.entities.match_basis import MatchBasis
from opportunity_agent.domain.shared.identifiers import EntityId


@dataclass(frozen=True, slots=True)
class ReleaseCannotLinkConstraintCommand:
    """Request to release one exact active constraint after decisive re-evaluation."""

    constraint_id: EntityId
    basis: tuple[MatchBasis, ...]
    rationale: str
    reviewed_by: str
    decided_at: datetime
    released_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "basis", tuple(self.basis))
