"""Pure policy for the canonical opportunity lifecycle transition matrix."""

from opportunity_agent.domain.opportunities.value_objects.opportunity_status import (
    OpportunityStatus,
)

_ALLOWED_TRANSITIONS: dict[OpportunityStatus, frozenset[OpportunityStatus]] = {
    OpportunityStatus.CANDIDATE: frozenset(
        {
            OpportunityStatus.REVIEW_REQUIRED,
            OpportunityStatus.PUBLISHABLE,
            OpportunityStatus.REJECTED,
        }
    ),
    OpportunityStatus.REVIEW_REQUIRED: frozenset(
        {
            OpportunityStatus.CANDIDATE,
            OpportunityStatus.PUBLISHABLE,
            OpportunityStatus.REJECTED,
        }
    ),
    OpportunityStatus.PUBLISHABLE: frozenset({OpportunityStatus.ACTIVE}),
    OpportunityStatus.ACTIVE: frozenset(
        {
            OpportunityStatus.EXPIRED,
            OpportunityStatus.CANCELLED,
            OpportunityStatus.ARCHIVED,
        }
    ),
    OpportunityStatus.EXPIRED: frozenset({OpportunityStatus.ARCHIVED}),
    OpportunityStatus.CANCELLED: frozenset({OpportunityStatus.ARCHIVED}),
    OpportunityStatus.REJECTED: frozenset({OpportunityStatus.ARCHIVED}),
    OpportunityStatus.ARCHIVED: frozenset(),
}


class OpportunityLifecyclePolicy:
    """Read-only lifecycle policy shared by application workflows and entities."""

    @staticmethod
    def can_transition(current: OpportunityStatus, target: OpportunityStatus) -> bool:
        """Return whether the design-approved lifecycle permits the transition."""
        return target in _ALLOWED_TRANSITIONS[current]
