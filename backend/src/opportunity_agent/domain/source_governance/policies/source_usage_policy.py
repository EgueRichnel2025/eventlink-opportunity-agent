"""Deterministic authorization checks performed before source acquisition."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)


class UsageDenialReason(StrEnum):
    """Stable, non-sensitive reasons why an acquisition must be refused."""

    GOVERNANCE_NOT_APPROVED = "GOVERNANCE_NOT_APPROVED"
    REVIEW_OVERDUE = "REVIEW_OVERDUE"
    SOURCE_NOT_OPERATIONAL = "SOURCE_NOT_OPERATIONAL"
    APPROVED_SCOPE_MISSING = "APPROVED_SCOPE_MISSING"
    OPERATION_OUTSIDE_SCOPE = "OPERATION_OUTSIDE_SCOPE"


@dataclass(frozen=True, slots=True)
class UsageDecision:
    """Result of a source-use policy evaluation."""

    allowed: bool
    denial_reason: UsageDenialReason | None = None

    def __post_init__(self) -> None:
        if self.allowed and self.denial_reason is not None:
            raise ValueError("An allowed usage decision cannot contain a denial reason.")
        if not self.allowed and self.denial_reason is None:
            raise ValueError("A denied usage decision must contain a reason.")


class SourceUsagePolicy:
    """Evaluate both governance approval and technical availability."""

    @staticmethod
    def evaluate(
        authorization: SourceAuthorization,
        *,
        operational_status: OperationalStatus,
        method: SourceAccessMethod,
        operation: SourceOperation,
        content_type: str,
        purpose: str,
        at: datetime,
    ) -> UsageDecision:
        """Allow only explicitly approved, current, enabled source operations."""
        if at.tzinfo is None or at.utcoffset() is None:
            raise ValueError("Policy evaluation time must be timezone-aware.")
        if authorization.governance_status is not GovernanceStatus.APPROVED:
            return UsageDecision(False, UsageDenialReason.GOVERNANCE_NOT_APPROVED)
        if authorization.review_due_at is not None and authorization.review_due_at <= at:
            return UsageDecision(False, UsageDenialReason.REVIEW_OVERDUE)
        if operational_status is not OperationalStatus.ENABLED:
            return UsageDecision(False, UsageDenialReason.SOURCE_NOT_OPERATIONAL)
        scope = authorization.approved_scope
        if scope is None:
            return UsageDecision(False, UsageDenialReason.APPROVED_SCOPE_MISSING)
        if not scope.allows(
            method=method,
            operation=operation,
            content_type=content_type,
            purpose=purpose,
        ):
            return UsageDecision(False, UsageDenialReason.OPERATION_OUTSIDE_SCOPE)
        return UsageDecision(True)
