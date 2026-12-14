"""Tests for scoped source authorization records."""

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta

import pytest

from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceGovernanceStatus,
)


def make_authorization(**overrides: object) -> SourceAuthorization:
    now = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
    values: dict[str, object] = {
        "authorization_id": new_entity_id(),
        "source_id": new_entity_id(),
        "access_method": "official_api",
        "content_type": "opportunity_listing",
        "purpose": "discovery",
        "operation": "search",
        "governance_status": SourceGovernanceStatus.APPROVED,
        "policy_reference": "https://source.example/terms",
        "policy_reviewed_at": now,
        "policy_version": "2026-12",
        "review_due_at": now + timedelta(days=90),
    }
    values.update(overrides)
    return SourceAuthorization(**values)  # type: ignore[arg-type]


def test_authorization_matches_only_its_exact_scope() -> None:
    authorization = make_authorization()

    assert authorization.matches_scope(
        source_id=authorization.source_id,
        access_method="official_api",
        content_type="opportunity_listing",
        purpose="discovery",
        operation="search",
    )
    assert not authorization.matches_scope(
        source_id=authorization.source_id,
        access_method="official_api",
        content_type="opportunity_listing",
        purpose="discovery",
        operation="fetch_details",
    )


def test_authorization_is_immutable() -> None:
    authorization = make_authorization()

    with pytest.raises(FrozenInstanceError):
        authorization.governance_status = SourceGovernanceStatus.SUSPENDED  # type: ignore[misc]


def test_empty_scope_dimensions_are_rejected() -> None:
    with pytest.raises(ValueError, match="access_method must not be empty"):
        make_authorization(access_method=" ")


def test_scope_dimensions_with_surrounding_whitespace_are_rejected() -> None:
    with pytest.raises(ValueError, match="purpose must not contain surrounding whitespace"):
        make_authorization(purpose=" discovery ")


def test_policy_review_timestamp_must_be_timezone_aware() -> None:
    with pytest.raises(ValueError, match="policy_reviewed_at must be timezone-aware"):
        make_authorization(policy_reviewed_at=datetime(2026, 12, 14, 12, 0))


def test_review_deadline_must_not_precede_policy_review() -> None:
    now = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
    with pytest.raises(ValueError, match="review_due_at must not precede"):
        make_authorization(review_due_at=now - timedelta(seconds=1))


def test_review_deadline_is_explicit_and_timezone_aware() -> None:
    authorization = make_authorization()
    now = authorization.policy_reviewed_at

    assert not authorization.is_review_due(now)
    assert authorization.is_review_due(authorization.review_due_at)  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="at must be timezone-aware"):
        authorization.is_review_due(datetime(2027, 3, 14, 12, 0))
