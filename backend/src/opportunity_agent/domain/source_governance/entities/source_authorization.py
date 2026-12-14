"""A reviewed authorization for one precise source-use scope."""

from dataclasses import dataclass
from datetime import datetime

from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceGovernanceStatus,
)


def _require_non_empty(value: str, field_name: str) -> None:
    if not value or not value.strip():
        raise ValueError(f"{field_name} must not be empty")
    if value != value.strip():
        raise ValueError(f"{field_name} must not contain surrounding whitespace")


def _require_aware(value: datetime, field_name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")


@dataclass(frozen=True, slots=True)
class SourceAuthorization:
    """Documented decision for one source/method/content/purpose/operation tuple.

    Multiple records may exist for one source so that a restriction or
    suspension can apply to one use scope without implicitly revoking others.
    """

    authorization_id: EntityId
    source_id: EntityId
    access_method: str
    content_type: str
    purpose: str
    operation: str
    governance_status: SourceGovernanceStatus
    policy_reference: str
    policy_reviewed_at: datetime
    policy_version: str | None = None
    review_due_at: datetime | None = None

    def __post_init__(self) -> None:
        for field_name in (
            "access_method",
            "content_type",
            "purpose",
            "operation",
            "policy_reference",
        ):
            _require_non_empty(getattr(self, field_name), field_name)
        if self.policy_version is not None:
            _require_non_empty(self.policy_version, "policy_version")

        _require_aware(self.policy_reviewed_at, "policy_reviewed_at")
        if self.review_due_at is not None:
            _require_aware(self.review_due_at, "review_due_at")
            if self.review_due_at < self.policy_reviewed_at:
                raise ValueError("review_due_at must not precede policy_reviewed_at")

    def matches_scope(
        self,
        *,
        source_id: EntityId,
        access_method: str,
        content_type: str,
        purpose: str,
        operation: str,
    ) -> bool:
        """Return whether this authorization describes the exact requested scope."""
        return (
            self.source_id == source_id
            and self.access_method == access_method
            and self.content_type == content_type
            and self.purpose == purpose
            and self.operation == operation
        )

    def is_review_due(self, at: datetime) -> bool:
        """Return whether the authorization has reached its review deadline."""
        _require_aware(at, "at")
        return self.review_due_at is not None and at >= self.review_due_at
