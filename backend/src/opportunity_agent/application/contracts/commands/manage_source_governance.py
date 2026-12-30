"""Explicit administrative commands for the source governance lifecycle."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
)
from opportunity_agent.domain.source_governance.value_objects.authoritative_field_grant import (
    AuthoritativeFieldGrant,
)


@dataclass(frozen=True, slots=True)
class RegisterSourceCommand:
    """Register a source in REVIEW_REQUIRED without granting usage permissions."""

    source_name: str
    actor: AuthenticatedActor
    change_reason: str


@dataclass(frozen=True, slots=True)
class ApproveSourceCommand:
    """Approve one precisely documented source scope."""

    source_id: EntityId
    actor: AuthenticatedActor
    approved_scope: ApprovedScope
    policy_reference: str
    policy_version: str
    change_reason: str
    review_due_at: datetime | None = None
    approved_hosts: frozenset[str] = frozenset()
    authoritative_fields: frozenset[AuthoritativeFieldGrant] = frozenset()


@dataclass(frozen=True, slots=True)
class RequestSourceReviewCommand:
    """Return a source to REVIEW_REQUIRED and stop new uses."""

    source_id: EntityId
    actor: AuthenticatedActor
    change_reason: str


@dataclass(frozen=True, slots=True)
class SuspendSourceCommand:
    """Temporarily suspend source use pending clarification or policy changes."""

    source_id: EntityId
    actor: AuthenticatedActor
    change_reason: str


@dataclass(frozen=True, slots=True)
class RejectSourceCommand:
    """Reject a source that is incompatible with project policy."""

    source_id: EntityId
    actor: AuthenticatedActor
    change_reason: str
