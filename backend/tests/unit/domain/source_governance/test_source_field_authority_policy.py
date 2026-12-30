"""Tests for explicit, versioned source authority per fact field."""

from datetime import UTC, datetime, timedelta

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.policies import SourceFieldAuthorityPolicy
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.authoritative_field_grant import (
    AuthoritativeFieldGrant,
    FieldAuthorityBasis,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    SourceAccessMethod,
    SourceOperation,
)

_NOW = datetime(2026, 12, 27, 16, 0, tzinfo=UTC)
_REFERENCE = "https://issuer.example.org/official-program"


def make_grant(
    *,
    category: str = "fellowship",
    field_path: str = "opportunity.title",
) -> AuthoritativeFieldGrant:
    return AuthoritativeFieldGrant(
        category=category,
        field_path=field_path,
        basis=FieldAuthorityBasis.OFFICIAL_ORGANIZER_OR_PROGRAM,
        basis_reference=_REFERENCE,
    )


def make_approved_authorization(
    *,
    grants: frozenset[AuthoritativeFieldGrant] = frozenset(),
    reviewed_at: datetime = _NOW - timedelta(days=1),
    review_due_at: datetime = _NOW + timedelta(days=90),
) -> SourceAuthorization:
    registered = SourceAuthorization.register("Official fellowship source")
    return registered.approve(
        scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.OFFICIAL_API,
                        operation=SourceOperation.ANALYZE_CONTENT,
                        content_type="application/json",
                        purpose="opportunity_discovery",
                    )
                }
            )
        ),
        policy_reference="https://issuer.example.org/terms",
        policy_version="2026-12",
        reviewed_at=reviewed_at,
        review_due_at=review_due_at,
        authoritative_fields=grants,
    )


@pytest.mark.parametrize(
    ("category", "field_path", "expected"),
    [
        (" Fellowship ", " opportunity.title ", ("fellowship", "opportunity.title")),
        (
            "research_funding",
            "funding.award_ceiling",
            ("research_funding", "funding.award_ceiling"),
        ),
    ],
)
def test_authoritative_field_grant_normalizes_category_and_field_path(
    category: str,
    field_path: str,
    expected: tuple[str, str],
) -> None:
    grant = make_grant(category=category, field_path=field_path)

    assert (grant.category, grant.field_path) == expected


@pytest.mark.parametrize(
    ("category", "field_path", "reference"),
    [
        ("*", "opportunity.title", _REFERENCE),
        ("fellowship", "Opportunity.Title", _REFERENCE),
        ("fellowship", "opportunity..title", _REFERENCE),
        ("fellowship", "opportunity.title", "http://issuer.example.org/official-program"),
        ("fellowship", "opportunity.title", "https://user:password@issuer.example.org/facts"),
        ("fellowship", "opportunity.title", "relative/path"),
    ],
)
def test_invalid_authority_scope_or_basis_reference_is_rejected(
    category: str,
    field_path: str,
    reference: str,
) -> None:
    with pytest.raises(InvalidValueObject):
        AuthoritativeFieldGrant(
            category=category,
            field_path=field_path,
            basis=FieldAuthorityBasis.OFFICIAL_ORGANIZER_OR_PROGRAM,
            basis_reference=reference,
        )


def test_new_or_previously_approved_source_has_no_implicit_authoritative_fields() -> None:
    registered = SourceAuthorization.register("Official source")
    approved = make_approved_authorization()

    assert registered.authoritative_fields == frozenset()
    assert approved.authoritative_fields == frozenset()
    assert not SourceFieldAuthorityPolicy.allows(
        approved,
        category="fellowship",
        field_path="opportunity.title",
        at=_NOW,
    )


def test_exact_approved_category_and_field_grant_allows_authority() -> None:
    authorization = make_approved_authorization(grants=frozenset({make_grant()}))

    assert SourceFieldAuthorityPolicy.allows(
        authorization,
        category="fellowship",
        field_path="opportunity.title",
        at=_NOW,
    )


@pytest.mark.parametrize(
    ("category", "field_path"),
    [
        ("grant", "opportunity.title"),
        ("fellowship", "application.deadline"),
        ("fellowship", "funding.award_ceiling"),
    ],
)
def test_authority_does_not_transfer_to_another_category_or_field(
    category: str,
    field_path: str,
) -> None:
    authorization = make_approved_authorization(grants=frozenset({make_grant()}))

    assert not SourceFieldAuthorityPolicy.allows(
        authorization,
        category=category,
        field_path=field_path,
        at=_NOW,
    )


def test_suspended_authorization_does_not_retain_usable_authority() -> None:
    authorization = make_approved_authorization(grants=frozenset({make_grant()})).suspend()

    assert not SourceFieldAuthorityPolicy.allows(
        authorization,
        category="fellowship",
        field_path="opportunity.title",
        at=_NOW,
    )


def test_future_governance_review_cannot_authorize_a_past_assessment() -> None:
    authorization = make_approved_authorization(
        grants=frozenset({make_grant()}),
        reviewed_at=_NOW + timedelta(seconds=1),
        review_due_at=_NOW + timedelta(days=90),
    )

    assert not SourceFieldAuthorityPolicy.allows(
        authorization,
        category="fellowship",
        field_path="opportunity.title",
        at=_NOW,
    )


def test_overdue_governance_review_invalidates_authority() -> None:
    authorization = make_approved_authorization(
        grants=frozenset({make_grant()}),
        review_due_at=_NOW,
    )

    assert not SourceFieldAuthorityPolicy.allows(
        authorization,
        category="fellowship",
        field_path="opportunity.title",
        at=_NOW,
    )


def test_missing_authorization_cannot_grant_authority() -> None:
    assert not SourceFieldAuthorityPolicy.allows(
        None,
        category="fellowship",
        field_path="opportunity.title",
        at=_NOW,
    )


def test_authority_evaluation_requires_aware_time() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        SourceFieldAuthorityPolicy.allows(
            make_approved_authorization(grants=frozenset({make_grant()})),
            category="fellowship",
            field_path="opportunity.title",
            at=datetime(2026, 12, 27, 16, 0),
        )
