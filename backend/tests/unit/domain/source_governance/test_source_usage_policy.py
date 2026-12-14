"""Tests for source authorization and usage policy."""

from datetime import UTC, datetime, timedelta

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.policies.source_usage_policy import (
    SourceUsagePolicy,
    UsageDecision,
    UsageDenialReason,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def approved_scope() -> ApprovedScope:
    return ApprovedScope(
        uses=frozenset(
            {
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_FEED,
                    operation=SourceOperation.DISCOVER,
                    content_type="application/rss+xml",
                    purpose="opportunity_discovery",
                ),
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_FEED,
                    operation=SourceOperation.FETCH_DETAILS,
                    content_type="text/html",
                    purpose="opportunity_discovery",
                ),
            }
        )
    )


def approved_source(*, due: datetime | None = NOW + timedelta(days=30)) -> SourceAuthorization:
    return SourceAuthorization.register("Official opportunity feed").approve(
        scope=approved_scope(),
        policy_reference="https://source.example/terms",
        policy_version="2026-12",
        reviewed_at=NOW,
        review_due_at=due,
    )


def evaluate(source: SourceAuthorization, **overrides: object):
    arguments: dict[str, object] = {
        "operational_status": OperationalStatus.ENABLED,
        "method": SourceAccessMethod.PUBLIC_FEED,
        "operation": SourceOperation.DISCOVER,
        "content_type": "application/rss+xml",
        "purpose": "opportunity_discovery",
        "at": NOW,
    }
    arguments.update(overrides)
    return SourceUsagePolicy.evaluate(source, **arguments)  # type: ignore[arg-type]


def test_registration_never_grants_access() -> None:
    source = SourceAuthorization.register("Official feed")

    assert source.governance_status is GovernanceStatus.REVIEW_REQUIRED
    decision = evaluate(source)
    assert not decision.allowed
    assert decision.denial_reason is UsageDenialReason.GOVERNANCE_NOT_APPROVED


def test_approval_requires_a_documented_scope_and_policy() -> None:
    source = SourceAuthorization.register("Official feed")

    with pytest.raises(InvariantViolation):
        SourceAuthorization(
            source_id=source.source_id,
            source_name=source.source_name,
            governance_status=GovernanceStatus.APPROVED,
        )


def test_approved_scope_allows_only_explicitly_approved_use() -> None:
    assert evaluate(approved_source()).allowed
    decision = evaluate(approved_source(), operation=SourceOperation.REDISTRIBUTE_CONTENT)
    assert decision.denial_reason is UsageDenialReason.OPERATION_OUTSIDE_SCOPE


def test_source_must_be_technically_enabled() -> None:
    for status in (
        OperationalStatus.DEGRADED,
        OperationalStatus.RATE_LIMITED,
        OperationalStatus.AUTH_REQUIRED,
        OperationalStatus.UNAVAILABLE,
        OperationalStatus.DISABLED,
    ):
        decision = evaluate(approved_source(), operational_status=status)
        assert decision.denial_reason is UsageDenialReason.SOURCE_NOT_OPERATIONAL


def test_expired_review_blocks_new_usage() -> None:
    decision = evaluate(approved_source(due=NOW))

    assert decision.denial_reason is UsageDenialReason.REVIEW_OVERDUE


def test_method_content_type_and_purpose_are_each_scoped() -> None:
    source = approved_source()
    assert evaluate(source, method=SourceAccessMethod.OFFICIAL_API).denial_reason is (
        UsageDenialReason.OPERATION_OUTSIDE_SCOPE
    )
    assert evaluate(source, content_type="application/pdf").denial_reason is (
        UsageDenialReason.OPERATION_OUTSIDE_SCOPE
    )
    assert evaluate(source, purpose="redistribution").denial_reason is (
        UsageDenialReason.OPERATION_OUTSIDE_SCOPE
    )


def test_policy_does_not_combine_dimensions_from_separate_approved_uses() -> None:
    source = approved_source()

    decision = evaluate(
        source,
        operation=SourceOperation.FETCH_DETAILS,
        content_type="application/rss+xml",
    )

    assert decision.denial_reason is UsageDenialReason.OPERATION_OUTSIDE_SCOPE


def test_review_suspension_and_rejection_revoke_usage() -> None:
    source = approved_source()

    for changed in (source.require_review(), source.suspend(), source.reject()):
        decision = evaluate(changed)
        assert not decision.allowed
        assert decision.denial_reason is UsageDenialReason.GOVERNANCE_NOT_APPROVED


def test_review_dates_must_be_timezone_aware_and_ordered() -> None:
    source = SourceAuthorization.register("Official feed")

    with pytest.raises(InvalidValueObject):
        source.approve(
            scope=approved_scope(),
            policy_reference="terms",
            policy_version="v1",
            reviewed_at=datetime(2026, 12, 14),
        )
    with pytest.raises(InvalidValueObject):
        source.approve(
            scope=approved_scope(),
            policy_reference="terms",
            policy_version="v1",
            reviewed_at=NOW,
            review_due_at=NOW - timedelta(seconds=1),
        )


def test_policy_rejects_naive_evaluation_time() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        evaluate(approved_source(), at=datetime(2026, 12, 14, 12, 0))


def test_policy_fails_closed_for_corrupt_approved_scope() -> None:
    source = approved_source()
    object.__setattr__(source, "approved_scope", None)

    decision = evaluate(source)

    assert decision.denial_reason is UsageDenialReason.APPROVED_SCOPE_MISSING


def test_usage_decision_enforces_allowed_and_denied_shape() -> None:
    with pytest.raises(ValueError):
        UsageDecision(True, UsageDenialReason.GOVERNANCE_NOT_APPROVED)
    with pytest.raises(ValueError):
        UsageDecision(False)
