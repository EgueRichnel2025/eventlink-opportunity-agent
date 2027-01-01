"""Tests for source authorization and usage policy."""

from datetime import UTC, datetime, timedelta

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id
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
        "source_id": source.source_id,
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


def test_health_check_requires_exact_approval_but_not_existing_enabled_state() -> None:
    source = SourceAuthorization.register("Official opportunity feed").approve(
        scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.PUBLIC_FEED,
                        operation=SourceOperation.CHECK_HEALTH,
                        content_type="application/rss+xml",
                        purpose="source_health_monitoring",
                    )
                }
            )
        ),
        policy_reference="https://source.example/terms",
        policy_version="2026-12",
        reviewed_at=NOW,
    )

    decision = SourceUsagePolicy.evaluate(
        source,
        source_id=source.source_id,
        operational_status=None,
        method=SourceAccessMethod.PUBLIC_FEED,
        operation=SourceOperation.CHECK_HEALTH,
        content_type="application/rss+xml",
        purpose="source_health_monitoring",
        at=NOW,
    )

    assert decision.allowed


def test_health_check_is_denied_when_its_exact_scope_is_not_approved() -> None:
    source = approved_source()
    decision = SourceUsagePolicy.evaluate(
        source,
        source_id=source.source_id,
        operational_status=None,
        method=SourceAccessMethod.PUBLIC_FEED,
        operation=SourceOperation.CHECK_HEALTH,
        content_type="application/rss+xml",
        purpose="source_health_monitoring",
        at=NOW,
    )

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
        assert decision.operational_status is status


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


def test_missing_authorization_is_denied_explicitly() -> None:
    decision = SourceUsagePolicy.evaluate(
        None,
        source_id=new_entity_id(),
        operational_status=OperationalStatus.ENABLED,
        method=SourceAccessMethod.PUBLIC_FEED,
        operation=SourceOperation.DISCOVER,
        content_type="application/rss+xml",
        purpose="opportunity_discovery",
        at=NOW,
    )

    assert decision.denial_reason is UsageDenialReason.AUTHORIZATION_MISSING


def test_authorization_for_another_source_is_denied() -> None:
    source = approved_source()
    decision = SourceUsagePolicy.evaluate(
        source,
        source_id=new_entity_id(),
        operational_status=OperationalStatus.ENABLED,
        method=SourceAccessMethod.PUBLIC_FEED,
        operation=SourceOperation.DISCOVER,
        content_type="application/rss+xml",
        purpose="opportunity_discovery",
        at=NOW,
    )

    assert decision.denial_reason is UsageDenialReason.AUTHORIZATION_SOURCE_MISMATCH


def test_content_storage_does_not_require_connector_to_remain_online() -> None:
    scope = ApprovedScope(
        uses=frozenset(
            {
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_FEED,
                    operation=SourceOperation.STORE_CONTENT,
                    content_type="text/html",
                    purpose="opportunity_discovery",
                )
            }
        )
    )
    source = SourceAuthorization.register("Official web page").approve(
        scope=scope,
        policy_reference="https://source.example/terms",
        policy_version="2026-12",
        reviewed_at=NOW,
    )

    decision = SourceUsagePolicy.evaluate(
        source,
        source_id=source.source_id,
        operational_status=OperationalStatus.UNAVAILABLE,
        method=SourceAccessMethod.PUBLIC_FEED,
        operation=SourceOperation.STORE_CONTENT,
        content_type="text/html",
        purpose="opportunity_discovery",
        at=NOW,
    )

    assert decision.allowed


def test_discovery_requires_an_enabled_operational_status() -> None:
    source = approved_source()
    decision = SourceUsagePolicy.evaluate(
        source,
        source_id=source.source_id,
        operational_status=None,
        method=SourceAccessMethod.PUBLIC_FEED,
        operation=SourceOperation.DISCOVER,
        content_type="application/rss+xml",
        purpose="opportunity_discovery",
        at=NOW,
    )

    assert decision.denial_reason is UsageDenialReason.SOURCE_NOT_OPERATIONAL
    assert decision.operational_status is None


def test_approved_discovery_scope_allows_bounded_recovery_health_probes() -> None:
    source = approved_source()

    for status in (
        None,
        OperationalStatus.DEGRADED,
        OperationalStatus.RATE_LIMITED,
        OperationalStatus.UNAVAILABLE,
    ):
        decision = evaluate(source, operational_status=status, is_health_probe=True)
        assert decision.allowed

    for status in (OperationalStatus.AUTH_REQUIRED, OperationalStatus.DISABLED):
        blocked = evaluate(source, operational_status=status, is_health_probe=True)
        assert blocked.denial_reason is UsageDenialReason.SOURCE_NOT_OPERATIONAL


def test_approved_public_page_scope_allows_only_an_exact_host_initial_fetch_probe() -> None:
    scope = ApprovedScope(
        uses=frozenset(
            {
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
                    operation=SourceOperation.FETCH_DETAILS,
                    content_type="text/html",
                    purpose="opportunity_official_provider_verification",
                ),
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
                    operation=SourceOperation.ANALYZE_CONTENT,
                    content_type="text/html",
                    purpose="opportunity_official_provider_verification",
                ),
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
                    operation=SourceOperation.STORE_CONTENT,
                    content_type="text/html",
                    purpose="opportunity_official_provider_verification",
                ),
            }
        )
    )
    source = SourceAuthorization.register("Official public page").approve(
        scope=scope,
        policy_reference="https://provider.example.test/terms",
        policy_version="2026-12",
        reviewed_at=NOW,
        approved_hosts=frozenset({"provider.example.test"}),
    )

    allowed = SourceUsagePolicy.evaluate(
        source,
        source_id=source.source_id,
        operational_status=None,
        method=SourceAccessMethod.PUBLIC_WEB_PAGE,
        operation=SourceOperation.FETCH_DETAILS,
        content_type="text/html",
        purpose="opportunity_official_provider_verification",
        at=NOW,
        is_health_probe=True,
        destination_host="provider.example.test",
    )
    assert allowed.allowed

    not_a_probe = SourceUsagePolicy.evaluate(
        source,
        source_id=source.source_id,
        operational_status=None,
        method=SourceAccessMethod.PUBLIC_WEB_PAGE,
        operation=SourceOperation.FETCH_DETAILS,
        content_type="text/html",
        purpose="opportunity_official_provider_verification",
        at=NOW,
        destination_host="provider.example.test",
    )
    assert not_a_probe.denial_reason is UsageDenialReason.SOURCE_NOT_OPERATIONAL

    wrong_host = SourceUsagePolicy.evaluate(
        source,
        source_id=source.source_id,
        operational_status=None,
        method=SourceAccessMethod.PUBLIC_WEB_PAGE,
        operation=SourceOperation.FETCH_DETAILS,
        content_type="text/html",
        purpose="opportunity_official_provider_verification",
        at=NOW,
        is_health_probe=True,
        destination_host="other.example.test",
    )
    assert wrong_host.denial_reason is UsageDenialReason.DESTINATION_HOST_NOT_APPROVED


def test_missing_content_type_is_denied_without_guessing() -> None:
    source = approved_source()
    decision = SourceUsagePolicy.evaluate(
        source,
        source_id=source.source_id,
        operational_status=OperationalStatus.ENABLED,
        method=SourceAccessMethod.PUBLIC_FEED,
        operation=SourceOperation.DISCOVER,
        content_type=None,
        purpose="opportunity_discovery",
        at=NOW,
    )

    assert decision.denial_reason is UsageDenialReason.CONTENT_TYPE_MISSING


def test_malformed_content_type_is_denied_with_a_stable_reason() -> None:
    decision = evaluate(approved_source(), content_type="text/")

    assert decision.denial_reason is UsageDenialReason.INVALID_USE_REQUEST


def approved_web_page_source() -> SourceAuthorization:
    return SourceAuthorization.register("Official provider page").approve(
        scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.PUBLIC_WEB_PAGE,
                        operation=SourceOperation.FETCH_DETAILS,
                        content_type="text/html",
                        purpose="opportunity_verification",
                    )
                }
            )
        ),
        policy_reference="https://provider.example/terms",
        policy_version="2026-12",
        reviewed_at=NOW,
        approved_hosts=frozenset({"provider.example"}),
    )


def evaluate_web_page(source: SourceAuthorization, destination_host: str | None):
    return SourceUsagePolicy.evaluate(
        source,
        source_id=source.source_id,
        operational_status=OperationalStatus.ENABLED,
        method=SourceAccessMethod.PUBLIC_WEB_PAGE,
        operation=SourceOperation.FETCH_DETAILS,
        content_type="text/html",
        purpose="opportunity_verification",
        at=NOW,
        destination_host=destination_host,
    )


def test_public_web_page_fetch_requires_the_exact_approved_host() -> None:
    source = approved_web_page_source()

    assert evaluate_web_page(source, "provider.example").allowed
    assert evaluate_web_page(source, "PROVIDER.EXAMPLE.").allowed
    assert evaluate_web_page(source, "apply.provider.example").denial_reason is (
        UsageDenialReason.DESTINATION_HOST_NOT_APPROVED
    )
    assert evaluate_web_page(source, "provider.example.attacker.example").denial_reason is (
        UsageDenialReason.DESTINATION_HOST_NOT_APPROVED
    )


def test_public_web_page_fetch_fails_closed_without_a_valid_approved_host() -> None:
    source = approved_web_page_source()

    assert evaluate_web_page(source, None).denial_reason is (
        UsageDenialReason.DESTINATION_HOST_REQUIRED
    )
    assert evaluate_web_page(source, "https://provider.example/apply").denial_reason is (
        UsageDenialReason.DESTINATION_HOST_NOT_APPROVED
    )
    assert evaluate_web_page(source, "127.0.0.1").denial_reason is (
        UsageDenialReason.DESTINATION_HOST_NOT_APPROVED
    )
