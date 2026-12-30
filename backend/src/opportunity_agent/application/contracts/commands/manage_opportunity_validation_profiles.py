"""Owner-only commands for the opportunity-validation profile lifecycle."""

from dataclasses import dataclass

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_rule_set import (
    OpportunityValidationRuleSet,
)


@dataclass(frozen=True, slots=True)
class CreateOpportunityValidationProfileDraftCommand:
    """Create a non-usable profile draft with a complete versioned rule definition."""

    rule_set: OpportunityValidationRuleSet
    context_key: str
    actor: AuthenticatedActor
    change_reason: str


@dataclass(frozen=True, slots=True)
class SubmitOpportunityValidationProfileForReviewCommand:
    """Submit one profile draft to the owner approval step."""

    profile_id: EntityId
    actor: AuthenticatedActor
    change_reason: str


@dataclass(frozen=True, slots=True)
class ApproveOpportunityValidationProfileCommand:
    """Approve a reviewed profile and replace any currently approved category/context profile."""

    profile_id: EntityId
    actor: AuthenticatedActor
    change_reason: str


@dataclass(frozen=True, slots=True)
class RetireOpportunityValidationProfileCommand:
    """Retire a currently approved profile without deleting its rule history."""

    profile_id: EntityId
    actor: AuthenticatedActor
    change_reason: str
