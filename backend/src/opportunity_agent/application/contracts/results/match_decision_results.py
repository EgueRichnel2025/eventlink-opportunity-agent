"""Result contracts for matching decisions and constraint revisions."""

from dataclasses import dataclass

from opportunity_agent.domain.matching.entities.cannot_link_constraint import CannotLinkConstraint
from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)


@dataclass(frozen=True, slots=True)
class RecordOpportunityMatchDecisionResult:
    """Recorded decision and the active constraint created or reused for a distinct pair."""

    decision: OpportunityMatchDecision
    cannot_link_constraint: CannotLinkConstraint | None
    already_recorded: bool = False


@dataclass(frozen=True, slots=True)
class ReleaseCannotLinkConstraintResult:
    """Recorded re-evaluation and its new released constraint revision."""

    decision: OpportunityMatchDecision
    released_constraint: CannotLinkConstraint
