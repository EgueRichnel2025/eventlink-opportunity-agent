"""Tests for immutable, auditable source authorization revisions."""

from datetime import UTC, datetime, timedelta

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)

NOW = datetime(2026, 12, 14, 16, 0, tzinfo=UTC)


def make_revision(**overrides: object) -> SourceAuthorizationRevision:
    authorization = SourceAuthorization.register("Official source")
    values: dict[str, object] = {
        "authorization": authorization,
        "version": 1,
        "recorded_at": NOW,
        "decided_by": "  project-owner  ",
        "change_reason": "  Source registered for governance review.  ",
    }
    values.update(overrides)
    return SourceAuthorizationRevision(**values)  # type: ignore[arg-type]


def test_revision_normalizes_actor_and_reason_and_preserves_authorization() -> None:
    revision = make_revision()

    assert revision.version == 1
    assert revision.authorization.governance_status.value == "REVIEW_REQUIRED"
    assert revision.decided_by == "project-owner"
    assert revision.change_reason == "Source registered for governance review."


def test_revision_is_immutable() -> None:
    from dataclasses import FrozenInstanceError

    revision = make_revision()
    with pytest.raises(FrozenInstanceError):
        revision.version = 2  # type: ignore[misc]


@pytest.mark.parametrize("version", [0, -1, True, 1.0])
def test_revision_rejects_invalid_version(version: object) -> None:
    with pytest.raises(InvalidValueObject, match="positive integer"):
        make_revision(version=version)


def test_revision_requires_timezone_aware_recording_time() -> None:
    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        make_revision(recorded_at=datetime(2026, 12, 14, 16, 0))


@pytest.mark.parametrize("field,value", [("decided_by", "  "), ("change_reason", "  ")])
def test_revision_requires_actor_and_reason(field: str, value: str) -> None:
    with pytest.raises(InvalidValueObject, match="must not be blank"):
        make_revision(**{field: value})


def test_revision_timestamp_is_independent_of_policy_review_deadline() -> None:
    revision = make_revision(recorded_at=NOW + timedelta(days=2))

    assert revision.recorded_at == NOW + timedelta(days=2)
    assert revision.authorization.reviewed_at is None
