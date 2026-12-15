"""Tests for fail-closed project-owner source governance authorization."""

from datetime import UTC, datetime, timedelta

import pytest

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import SourceGovernancePermissionDenied
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer

NOW = datetime.now(UTC)
OWNER_ISSUER = "https://identity.example.test"
OWNER_SUBJECT = "project-owner-01"


def actor(
    *,
    issuer: str = OWNER_ISSUER,
    subject: str = OWNER_SUBJECT,
    authenticated_at: datetime = NOW,
) -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=issuer,
        subject=subject,
        authenticated_at=authenticated_at,
        authentication_method="test-bearer",
    )


def authorizer(
    *,
    issuer: str | None = OWNER_ISSUER,
    subject: str | None = OWNER_SUBJECT,
) -> ProjectOwnerSourceGovernanceAuthorizer:
    return ProjectOwnerSourceGovernanceAuthorizer(
        owner_issuer=issuer,
        owner_subject=subject,
    )


@pytest.mark.parametrize("permission", list(SourceGovernancePermission))
def test_exact_configured_owner_can_perform_governance_action(
    permission: SourceGovernancePermission,
) -> None:
    authorizer().require_permission(actor(), permission)


@pytest.mark.parametrize(
    ("issuer", "subject", "reason"),
    [
        ("https://other-issuer.example", OWNER_SUBJECT, "ACTOR_IS_NOT_PROJECT_OWNER"),
        (OWNER_ISSUER, "another-subject", "ACTOR_IS_NOT_PROJECT_OWNER"),
    ],
)
def test_non_owner_is_denied_even_when_issuer_or_subject_partially_matches(
    issuer: str,
    subject: str,
    reason: str,
) -> None:
    with pytest.raises(SourceGovernancePermissionDenied) as error:
        authorizer().require_permission(
            actor(issuer=issuer, subject=subject),
            SourceGovernancePermission.APPROVE_SOURCE,
        )

    assert error.value.reason == reason
    assert error.value.code == "SOURCE_GOVERNANCE_PERMISSION_DENIED"


@pytest.mark.parametrize(
    ("issuer", "subject"),
    [(None, OWNER_SUBJECT), (OWNER_ISSUER, None), ("  ", "  ")],
)
def test_missing_owner_configuration_fails_closed(issuer: str | None, subject: str | None) -> None:
    with pytest.raises(SourceGovernancePermissionDenied) as error:
        authorizer(issuer=issuer, subject=subject).require_permission(
            actor(),
            SourceGovernancePermission.SUSPEND_SOURCE,
        )

    assert error.value.reason == "PROJECT_OWNER_NOT_CONFIGURED"


def test_future_authenticated_at_is_rejected() -> None:
    with pytest.raises(SourceGovernancePermissionDenied) as error:
        authorizer().require_permission(
            actor(authenticated_at=NOW + timedelta(minutes=1)),
            SourceGovernancePermission.REJECT_SOURCE,
        )

    assert error.value.reason == "ACTOR_AUTHENTICATION_TIME_INVALID"


def test_actor_reference_is_stable_and_contains_no_bearer_secret() -> None:
    authenticated = actor()

    assert authenticated.audit_reference == f'["{OWNER_ISSUER}","{OWNER_SUBJECT}"]'
    assert "test-bearer" not in authenticated.audit_reference


@pytest.mark.parametrize(
    "values",
    [
        {"issuer": " ", "subject": OWNER_SUBJECT, "authentication_method": "test"},
        {"issuer": OWNER_ISSUER, "subject": " ", "authentication_method": "test"},
        {"issuer": OWNER_ISSUER, "subject": OWNER_SUBJECT, "authentication_method": " "},
    ],
)
def test_authenticated_actor_rejects_blank_identity_fields(values: dict[str, str]) -> None:
    from opportunity_agent.domain.shared.errors import InvalidValueObject

    with pytest.raises(InvalidValueObject, match="must not be blank"):
        AuthenticatedActor(
            issuer=values["issuer"],
            subject=values["subject"],
            authenticated_at=NOW,
            authentication_method=values["authentication_method"],
        )


def test_authenticated_actor_rejects_naive_authentication_time() -> None:
    from opportunity_agent.domain.shared.errors import InvalidValueObject

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        AuthenticatedActor(
            issuer=OWNER_ISSUER,
            subject=OWNER_SUBJECT,
            authenticated_at=datetime(2026, 12, 15, 5, 0),
            authentication_method="test-bearer",
        )
