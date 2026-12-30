"""Immutable source authorization record with explicit governance changes."""

from dataclasses import dataclass, replace
from datetime import datetime

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.value_objects import (
    ApprovedScope,
    AuthoritativeFieldGrant,
    GovernanceStatus,
    normalize_approved_host,
)


def _require_aware(value: datetime, field: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise InvalidValueObject(f"{field} must be timezone-aware.")


@dataclass(frozen=True, slots=True)
class SourceAuthorization:
    """Governance record for one logical source and its reviewed policy."""

    source_id: EntityId
    source_name: str
    governance_status: GovernanceStatus
    approved_scope: ApprovedScope | None = None
    approved_hosts: frozenset[str] = frozenset()
    policy_reference: str | None = None
    policy_version: str | None = None
    reviewed_at: datetime | None = None
    review_due_at: datetime | None = None
    authoritative_fields: frozenset[AuthoritativeFieldGrant] = frozenset()

    def __post_init__(self) -> None:
        name = self.source_name.strip()
        if not name:
            raise InvalidValueObject("Source name must not be blank.")
        object.__setattr__(self, "source_name", name)
        try:
            normalized_hosts = frozenset(
                normalize_approved_host(host) for host in self.approved_hosts
            )
        except TypeError as error:
            raise InvalidValueObject(
                "Approved hosts must be an iterable of DNS hostnames."
            ) from error
        object.__setattr__(self, "approved_hosts", normalized_hosts)
        try:
            normalized_authorities = frozenset(self.authoritative_fields)
        except TypeError as error:
            raise InvalidValueObject(
                "Authoritative field grants must be an iterable of reviewed grants."
            ) from error
        if not all(type(grant) is AuthoritativeFieldGrant for grant in normalized_authorities):
            raise InvalidValueObject(
                "Authoritative fields accept only explicit AuthoritativeFieldGrant entries."
            )
        object.__setattr__(self, "authoritative_fields", normalized_authorities)
        if self.reviewed_at is not None:
            _require_aware(self.reviewed_at, "reviewed_at")
        if self.review_due_at is not None:
            _require_aware(self.review_due_at, "review_due_at")
        if self.reviewed_at and self.review_due_at and self.review_due_at < self.reviewed_at:
            raise InvalidValueObject("Review due date must not precede the review date.")
        if self.governance_status is GovernanceStatus.APPROVED:
            required = (
                self.approved_scope,
                self.policy_reference,
                self.policy_version,
                self.reviewed_at,
            )
            if any(value is None for value in required):
                raise InvariantViolation(
                    "APPROVAL_REQUIRES_EVIDENCE",
                    "An approved source requires a bounded scope and reviewed policy reference.",
                )
            if not self.policy_reference or not self.policy_reference.strip():
                raise InvalidValueObject("Policy reference must not be blank.")
            if not self.policy_version or not self.policy_version.strip():
                raise InvalidValueObject("Policy version must not be blank.")
            object.__setattr__(self, "policy_reference", self.policy_reference.strip())
            object.__setattr__(self, "policy_version", self.policy_version.strip())

    @classmethod
    def register(cls, source_name: str) -> SourceAuthorization:
        """Register a source without granting permission to access it."""
        return cls(
            source_id=new_entity_id(),
            source_name=source_name,
            governance_status=GovernanceStatus.REVIEW_REQUIRED,
        )

    def approve(
        self,
        *,
        scope: ApprovedScope,
        policy_reference: str,
        policy_version: str,
        reviewed_at: datetime,
        review_due_at: datetime | None = None,
        approved_hosts: frozenset[str] = frozenset(),
        authoritative_fields: frozenset[AuthoritativeFieldGrant] = frozenset(),
    ) -> SourceAuthorization:
        """Record a new documented approval; never infer one from availability."""
        return replace(
            self,
            governance_status=GovernanceStatus.APPROVED,
            approved_scope=scope,
            approved_hosts=approved_hosts,
            authoritative_fields=authoritative_fields,
            policy_reference=policy_reference,
            policy_version=policy_version,
            reviewed_at=reviewed_at,
            review_due_at=review_due_at,
        )

    def require_review(self) -> SourceAuthorization:
        """Suspend new uses pending review while preserving the prior scope."""
        return replace(self, governance_status=GovernanceStatus.REVIEW_REQUIRED)

    def suspend(self) -> SourceAuthorization:
        """Suspend use as a precaution or following a temporary revocation."""
        return replace(self, governance_status=GovernanceStatus.SUSPENDED)

    def reject(self) -> SourceAuthorization:
        """Reject a source or method that is incompatible with project policy."""
        return replace(self, governance_status=GovernanceStatus.REJECTED)
