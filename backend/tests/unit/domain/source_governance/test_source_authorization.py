"""Tests for immutable, explicitly scoped source authorization records."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    SourceAccessMethod,
    SourceOperation,
)

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def make_scope() -> ApprovedScope:
    return ApprovedScope(
        uses=frozenset(
            {
                ApprovedUse(
                    access_method=SourceAccessMethod.OFFICIAL_API,
                    operation=SourceOperation.DISCOVER,
                    content_type="application/json",
                    purpose="opportunity_discovery",
                )
            }
        )
    )


def make_authorization(**overrides: object) -> SourceAuthorization:
    return SourceAuthorization.register("Official opportunity API").approve(
        scope=overrides.get("scope", make_scope()),  # type: ignore[arg-type]
        policy_reference=str(overrides.get("policy_reference", "https://source.example/terms")),
        policy_version=str(overrides.get("policy_version", "2026-12")),
        reviewed_at=overrides.get("reviewed_at", NOW),  # type: ignore[arg-type]
        review_due_at=overrides.get("review_due_at", NOW + timedelta(days=90)),  # type: ignore[arg-type]
    )


def test_approved_use_rejects_untyped_method_and_operation_strings() -> None:
    with pytest.raises(InvalidValueObject):
        ApprovedUse(
            access_method="PUBLIC_FEED",  # type: ignore[arg-type]
            operation=SourceOperation.DISCOVER,
            content_type="application/rss+xml",
            purpose="opportunity_discovery",
        )
    with pytest.raises(InvalidValueObject):
        ApprovedUse(
            access_method=SourceAccessMethod.PUBLIC_FEED,
            operation="DISCOVER",  # type: ignore[arg-type]
            content_type="application/rss+xml",
            purpose="opportunity_discovery",
        )


def test_authorization_is_immutable() -> None:
    authorization = make_authorization()

    with pytest.raises(FrozenInstanceError):
        authorization.governance_status = GovernanceStatus.SUSPENDED  # type: ignore[misc]


def test_authorization_normalizes_policy_references() -> None:
    authorization = make_authorization(
        policy_reference=" https://source.example/terms ",
        policy_version=" 2026-12 ",
    )

    assert authorization.policy_reference == "https://source.example/terms"
    assert authorization.policy_version == "2026-12"


def test_authorization_requires_timezone_aware_review_times() -> None:
    with pytest.raises(InvalidValueObject):
        make_authorization(reviewed_at=datetime(2026, 12, 14, 12, 0))


def test_review_deadline_must_not_precede_policy_review() -> None:
    with pytest.raises(InvalidValueObject):
        make_authorization(review_due_at=NOW - timedelta(seconds=1))


def test_registration_starts_in_review_required_state() -> None:
    authorization = SourceAuthorization.register("Official opportunity API")

    assert authorization.governance_status is GovernanceStatus.REVIEW_REQUIRED
    assert authorization.approved_scope is None


def test_approval_can_be_replaced_only_with_an_explicit_scope() -> None:
    authorization = make_authorization()
    suspended = authorization.suspend()

    assert suspended.governance_status is GovernanceStatus.SUSPENDED
    assert suspended.approved_scope == authorization.approved_scope
    assert authorization.governance_status is GovernanceStatus.APPROVED


def test_authorization_rejects_blank_source_and_policy_metadata() -> None:
    with pytest.raises(InvalidValueObject):
        SourceAuthorization.register("  ")
    with pytest.raises(InvalidValueObject):
        make_authorization(policy_reference="  ")
    with pytest.raises(InvalidValueObject):
        make_authorization(policy_version="  ")


def test_approved_scope_rejects_empty_and_wildcard_permissions() -> None:
    with pytest.raises(InvalidValueObject):
        ApprovedScope(uses=frozenset())
    with pytest.raises(InvalidValueObject):
        ApprovedUse(
            access_method=SourceAccessMethod.OFFICIAL_API,
            operation=SourceOperation.DISCOVER,
            content_type="*/*",
            purpose="opportunity_discovery",
        )
    with pytest.raises(InvalidValueObject):
        ApprovedUse(
            access_method=SourceAccessMethod.OFFICIAL_API,
            operation=SourceOperation.DISCOVER,
            content_type="application/json",
            purpose="*",
        )


def test_approved_scope_requires_complete_exact_permission_tuples() -> None:
    with pytest.raises(InvalidValueObject):
        ApprovedUse(
            access_method=SourceAccessMethod.OFFICIAL_API,
            operation=SourceOperation.DISCOVER,
            content_type=" ",
            purpose="opportunity_discovery",
        )
    with pytest.raises(InvalidValueObject):
        ApprovedUse(
            access_method=SourceAccessMethod.OFFICIAL_API,
            operation=SourceOperation.DISCOVER,
            content_type="application/json",
            purpose=" ",
        )


def test_approved_scope_does_not_create_cross_product_permissions() -> None:
    scope = ApprovedScope(
        uses=frozenset(
            {
                ApprovedUse(
                    access_method=SourceAccessMethod.OFFICIAL_API,
                    operation=SourceOperation.DISCOVER,
                    content_type="application/json",
                    purpose="opportunity_discovery",
                ),
                ApprovedUse(
                    access_method=SourceAccessMethod.PUBLIC_FEED,
                    operation=SourceOperation.DISCOVER,
                    content_type="application/rss+xml",
                    purpose="opportunity_discovery",
                ),
            }
        )
    )

    assert scope.allows(
        method=SourceAccessMethod.OFFICIAL_API,
        operation=SourceOperation.DISCOVER,
        content_type="application/json",
        purpose="opportunity_discovery",
    )
    assert not scope.allows(
        method=SourceAccessMethod.OFFICIAL_API,
        operation=SourceOperation.DISCOVER,
        content_type="application/rss+xml",
        purpose="opportunity_discovery",
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (" PROVIDER.EXAMPLE. ", "provider.example"),
        ("xn--bcher-kva.example", "xn--bcher-kva.example"),
    ],
)
def test_approved_hosts_are_normalized_as_exact_dns_names(value: str, expected: str) -> None:
    authorization = SourceAuthorization.register("Official provider").approve(
        scope=make_scope(),
        policy_reference="https://provider.example/terms",
        policy_version="2026-12",
        reviewed_at=NOW,
        approved_hosts=frozenset({value}),
    )

    assert authorization.approved_hosts == frozenset({expected})


@pytest.mark.parametrize(
    "value",
    [
        "https://provider.example/path",
        "127.0.0.1",
        "localhost",
        "internal.local",
        "provider.example:8443",
        "attacker..example",
    ],
)
def test_approved_hosts_reject_urls_ips_and_invalid_dns_names(value: str) -> None:
    with pytest.raises(InvalidValueObject):
        SourceAuthorization.register("Invalid provider").approve(
            scope=make_scope(),
            policy_reference="terms",
            policy_version="2026-12",
            reviewed_at=NOW,
            approved_hosts=frozenset({value}),
        )
