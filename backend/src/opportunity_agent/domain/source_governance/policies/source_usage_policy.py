"""Deterministic authorization checks for source operations."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.value_objects import normalize_approved_host
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)


class UsageDenialReason(StrEnum):
    """Stable, non-sensitive reasons why a source operation must be refused."""

    AUTHORIZATION_MISSING = "AUTHORIZATION_MISSING"
    AUTHORIZATION_SOURCE_MISMATCH = "AUTHORIZATION_SOURCE_MISMATCH"
    GOVERNANCE_NOT_APPROVED = "GOVERNANCE_NOT_APPROVED"
    REVIEW_OVERDUE = "REVIEW_OVERDUE"
    SOURCE_NOT_OPERATIONAL = "SOURCE_NOT_OPERATIONAL"
    APPROVED_SCOPE_MISSING = "APPROVED_SCOPE_MISSING"
    CONTENT_TYPE_MISSING = "CONTENT_TYPE_MISSING"
    INVALID_USE_REQUEST = "INVALID_USE_REQUEST"
    OPERATION_OUTSIDE_SCOPE = "OPERATION_OUTSIDE_SCOPE"
    DESTINATION_HOST_REQUIRED = "DESTINATION_HOST_REQUIRED"
    DESTINATION_HOST_NOT_APPROVED = "DESTINATION_HOST_NOT_APPROVED"


@dataclass(frozen=True, slots=True)
class UsageDecision:
    """Result of a source-use policy evaluation."""

    allowed: bool
    denial_reason: UsageDenialReason | None = None
    operational_status: OperationalStatus | None = None

    def __post_init__(self) -> None:
        if self.allowed and (self.denial_reason is not None or self.operational_status is not None):
            raise ValueError("An allowed usage decision cannot contain denial metadata.")
        if not self.allowed and self.denial_reason is None:
            raise ValueError("A denied usage decision must contain a reason.")
        if (
            self.operational_status is not None
            and self.denial_reason is not UsageDenialReason.SOURCE_NOT_OPERATIONAL
        ):
            raise ValueError("Operational status is only valid for an operational denial.")


class SourceUsagePolicy:
    """Evaluate exact governance scope and technical readiness where network access is needed."""

    @staticmethod
    def evaluate(
        authorization: SourceAuthorization | None,
        *,
        source_id: EntityId,
        operational_status: OperationalStatus | None,
        method: SourceAccessMethod,
        operation: SourceOperation,
        content_type: str | None,
        purpose: str,
        at: datetime,
        is_health_probe: bool = False,
        destination_host: str | None = None,
    ) -> UsageDecision:
        """Allow only explicitly scoped, current use; fail closed when evidence is absent."""
        if at.tzinfo is None or at.utcoffset() is None:
            raise ValueError("Policy evaluation time must be timezone-aware.")
        if authorization is None:
            return UsageDecision(False, UsageDenialReason.AUTHORIZATION_MISSING)
        if authorization.source_id != source_id:
            return UsageDecision(False, UsageDenialReason.AUTHORIZATION_SOURCE_MISMATCH)
        if authorization.governance_status is not GovernanceStatus.APPROVED:
            return UsageDecision(False, UsageDenialReason.GOVERNANCE_NOT_APPROVED)
        if authorization.review_due_at is not None and authorization.review_due_at <= at:
            return UsageDecision(False, UsageDenialReason.REVIEW_OVERDUE)
        if (
            operation
            in {
                SourceOperation.DISCOVER,
                SourceOperation.FETCH_DETAILS,
                SourceOperation.TRANSFER_MEDIA,
            }
            and operational_status is not OperationalStatus.ENABLED
        ):
            permitted_initial_probe = (
                is_health_probe
                and (
                    operation is SourceOperation.DISCOVER
                    or (
                        operation is SourceOperation.FETCH_DETAILS
                        and method is SourceAccessMethod.PUBLIC_WEB_PAGE
                    )
                )
                and operational_status
                in {
                    None,
                    OperationalStatus.DEGRADED,
                    OperationalStatus.RATE_LIMITED,
                    OperationalStatus.UNAVAILABLE,
                }
            )
            if not permitted_initial_probe:
                return UsageDecision(
                    False,
                    UsageDenialReason.SOURCE_NOT_OPERATIONAL,
                    operational_status,
                )
        scope = authorization.approved_scope
        if scope is None:
            return UsageDecision(False, UsageDenialReason.APPROVED_SCOPE_MISSING)
        if content_type is None:
            return UsageDecision(False, UsageDenialReason.CONTENT_TYPE_MISSING)
        if not purpose.strip() or purpose.strip() == "*":
            return UsageDecision(False, UsageDenialReason.OPERATION_OUTSIDE_SCOPE)
        try:
            is_allowed = scope.allows(
                method=method,
                operation=operation,
                content_type=content_type,
                purpose=purpose,
            )
        except InvalidValueObject:
            return UsageDecision(False, UsageDenialReason.INVALID_USE_REQUEST)
        if not is_allowed:
            return UsageDecision(False, UsageDenialReason.OPERATION_OUTSIDE_SCOPE)
        if (
            method is SourceAccessMethod.PUBLIC_WEB_PAGE
            and operation is SourceOperation.FETCH_DETAILS
        ):
            if destination_host is None or not destination_host.strip():
                return UsageDecision(False, UsageDenialReason.DESTINATION_HOST_REQUIRED)
            try:
                normalized_host = normalize_approved_host(destination_host)
            except InvalidValueObject:
                return UsageDecision(False, UsageDenialReason.DESTINATION_HOST_NOT_APPROVED)
            if normalized_host not in authorization.approved_hosts:
                return UsageDecision(False, UsageDenialReason.DESTINATION_HOST_NOT_APPROVED)
        return UsageDecision(True)
