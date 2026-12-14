"""Persistence-independent repository contracts for opportunity matching."""

from typing import Protocol

from opportunity_agent.domain.matching.entities.cannot_link_constraint import CannotLinkConstraint
from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)
from opportunity_agent.domain.shared.identifiers import EntityId


class OpportunityMatchDecisionRepository(Protocol):
    """Append-only storage for reviewed or policy-produced match decisions."""

    async def add(self, decision: OpportunityMatchDecision) -> None:
        """Append a decision without overwriting earlier audit records."""


class CannotLinkConstraintRepository(Protocol):
    """Version-aware storage for pair-specific identity-separation constraints."""

    async def list_active_for_pair(
        self,
        opportunity_a_id: EntityId,
        opportunity_b_id: EntityId,
    ) -> tuple[CannotLinkConstraint, ...]:
        """Return the current active constraints for an unordered opportunity pair."""
        ...

    async def get_current(self, constraint_id: EntityId) -> CannotLinkConstraint | None:
        """Return the latest revision, including a released revision, for one constraint."""
        ...

    async def add_initial(self, constraint: CannotLinkConstraint) -> None:
        """Append a new version-one constraint, enforcing one active constraint per pair."""

    async def add_revision(
        self,
        revision: CannotLinkConstraint,
        *,
        expected_previous_revision_id: EntityId,
    ) -> None:
        """Append a revision only if the expected previous revision is still current."""
