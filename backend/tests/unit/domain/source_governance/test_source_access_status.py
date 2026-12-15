"""Tests for distinct source operational and governance states."""

from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
    SourceOperation,
)


def test_operational_statuses_describe_technical_availability() -> None:
    assert {status.value for status in OperationalStatus} == {
        "ENABLED",
        "DEGRADED",
        "RATE_LIMITED",
        "AUTH_REQUIRED",
        "UNAVAILABLE",
        "DISABLED",
    }


def test_governance_statuses_describe_permission_review() -> None:
    assert {status.value for status in GovernanceStatus} == {
        "APPROVED",
        "REVIEW_REQUIRED",
        "SUSPENDED",
        "REJECTED",
    }


def test_health_check_is_an_explicit_source_operation() -> None:
    assert SourceOperation.CHECK_HEALTH.value == "CHECK_HEALTH"


def test_operational_availability_does_not_imply_governance_approval() -> None:
    assert OperationalStatus.ENABLED is not GovernanceStatus.APPROVED
