"""Tests for fail-closed deployment configuration of the project owner."""

import pytest

from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import SourceGovernancePermissionDenied
from opportunity_agent.configuration import SourceGovernanceSettings


def clear_owner_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SOURCE_GOVERNANCE_OWNER_ISSUER", raising=False)
    monkeypatch.delenv("SOURCE_GOVERNANCE_OWNER_SUBJECT", raising=False)


def owner_actor() -> AuthenticatedActor:
    from datetime import UTC, datetime

    return AuthenticatedActor(
        issuer="https://identity.example.test",
        subject="project-owner-01",
        authenticated_at=datetime.now(UTC),
        authentication_method="test-bearer",
    )


def test_settings_load_exact_owner_identity_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_owner_environment(monkeypatch)
    monkeypatch.setenv(
        "SOURCE_GOVERNANCE_OWNER_ISSUER",
        " https://identity.example.test ",
    )
    monkeypatch.setenv("SOURCE_GOVERNANCE_OWNER_SUBJECT", " project-owner-01 ")

    settings = SourceGovernanceSettings()
    settings.create_authorizer().require_permission(
        owner_actor(),
        SourceGovernancePermission.APPROVE_SOURCE,
    )

    assert settings.owner_issuer == "https://identity.example.test"
    assert settings.owner_subject == "project-owner-01"


def test_missing_owner_environment_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_owner_environment(monkeypatch)
    settings = SourceGovernanceSettings()

    with pytest.raises(SourceGovernancePermissionDenied) as error:
        settings.create_authorizer().require_permission(
            owner_actor(),
            SourceGovernancePermission.REGISTER_SOURCE,
        )

    assert error.value.reason == "PROJECT_OWNER_NOT_CONFIGURED"


def test_partial_owner_environment_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    clear_owner_environment(monkeypatch)
    monkeypatch.setenv("SOURCE_GOVERNANCE_OWNER_ISSUER", "https://identity.example.test")
    settings = SourceGovernanceSettings()

    with pytest.raises(SourceGovernancePermissionDenied) as error:
        settings.create_authorizer().require_permission(
            owner_actor(),
            SourceGovernancePermission.SUSPEND_SOURCE,
        )

    assert error.value.reason == "PROJECT_OWNER_NOT_CONFIGURED"


def test_blank_owner_environment_is_treated_as_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_owner_environment(monkeypatch)
    monkeypatch.setenv("SOURCE_GOVERNANCE_OWNER_ISSUER", "  ")
    monkeypatch.setenv("SOURCE_GOVERNANCE_OWNER_SUBJECT", "  ")

    settings = SourceGovernanceSettings()

    assert settings.owner_issuer is None
    assert settings.owner_subject is None
