"""HTTP integration tests for owner-only opportunity-validation profile administration."""

from copy import deepcopy
from datetime import UTC, datetime
from typing import Self
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI

from opportunity_agent.api.v1.admin import opportunity_validation_profiles_router
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import InvalidAccessToken
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.opportunity_validation_profiles import (
    ListOpportunityValidationProfileHistory,
    ListOpportunityValidationProfiles,
    ManageOpportunityValidationProfiles,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)

OWNER_ISSUER = "https://identity.example.test/realms/eventlink"
OWNER_SUBJECT = "project-owner-01"
NON_OWNER_SUBJECT = "ordinary-user-99"


def make_actor(subject: str = OWNER_SUBJECT) -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject=subject,
        authenticated_at=datetime.now(UTC),
        authentication_method="test-jwks-verifier",
    )


class StubAccessTokenVerifier:
    """Map test bearer credentials to identities without trusting request claims."""

    async def verify(self, token: str) -> AuthenticatedActor:
        if token == "owner-token":
            return make_actor()
        if token == "non-owner-token":
            return make_actor(NON_OWNER_SUBJECT)
        raise InvalidAccessToken()


class MemoryProfileRepository:
    """In-memory current/history registry with approved category/context uniqueness."""

    def __init__(self) -> None:
        self.current: dict[EntityId, OpportunityValidationProfileRevision] = {}
        self.history: dict[EntityId, list[OpportunityValidationProfileRevision]] = {}

    async def get_current(self, profile_id: EntityId, *, for_update: bool = False):
        return self.current.get(profile_id)

    async def list_current_page(
        self,
        *,
        category: str | None,
        context_key: str | None,
        status: OpportunityValidationProfileStatus | None,
        limit: int,
        offset: int,
    ):
        items = [
            revision
            for revision in self.current.values()
            if (category is None or revision.rule_set.category == category)
            and (context_key is None or revision.context_key == context_key)
            and (status is None or revision.status is status)
        ]
        items.sort(
            key=lambda item: (
                item.rule_set.category,
                item.context_key,
                item.rule_set.version,
                str(item.profile_id),
            )
        )
        return tuple(items[offset : offset + limit]), len(items)

    async def list_versions(self, profile_id: EntityId, *, limit: int, offset: int):
        revisions = tuple(reversed(self.history.get(profile_id, [])))
        return revisions[offset : offset + limit], len(revisions)

    async def add_initial(self, revision: OpportunityValidationProfileRevision) -> None:
        if revision.profile_id in self.current:
            raise RuntimeError("duplicate profile ID")
        identity = (
            revision.rule_set.category,
            revision.context_key,
            revision.rule_set.version,
        )
        if any(
            (
                item.rule_set.category,
                item.context_key,
                item.rule_set.version,
            )
            == identity
            for item in self.current.values()
        ):
            raise RuntimeError("duplicate profile version")
        self.current[revision.profile_id] = revision
        self.history[revision.profile_id] = [revision]

    async def add_revision(
        self,
        revision: OpportunityValidationProfileRevision,
        *,
        expected_previous_revision: int,
    ) -> None:
        current = self.current.get(revision.profile_id)
        if current is None or current.revision != expected_previous_revision:
            raise RuntimeError("stale profile revision")
        if revision.rule_set != current.rule_set or revision.context_key != current.context_key:
            raise RuntimeError("profile rules are immutable")
        if revision.status is OpportunityValidationProfileStatus.APPROVED and any(
            other.profile_id != revision.profile_id
            and other.rule_set.category == revision.rule_set.category
            and other.context_key == revision.context_key
            and other.status is OpportunityValidationProfileStatus.APPROVED
            for other in self.current.values()
        ):
            raise RuntimeError("another approved profile is active")
        self.current[revision.profile_id] = revision
        self.history[revision.profile_id].append(revision)


class MemoryCatalogUnitOfWork:
    """Transaction-compatible profile registry used by isolated HTTP tests."""

    def __init__(self) -> None:
        self.opportunity_validation_profiles = MemoryProfileRepository()
        self.commits = 0
        self.rollbacks = 0
        self._snapshot = None

    async def __aenter__(self) -> Self:
        self._snapshot = deepcopy(self.opportunity_validation_profiles)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if exc_type is not None:
            self.opportunity_validation_profiles = self._snapshot
            self.rollbacks += 1
        self._snapshot = None

    async def commit(self) -> None:
        self.commits += 1


def make_app(*, include_service: bool = True) -> tuple[FastAPI, MemoryCatalogUnitOfWork | None]:
    app = FastAPI()
    app.include_router(opportunity_validation_profiles_router)
    app.state.access_token_verifier = StubAccessTokenVerifier()
    unit_of_work: MemoryCatalogUnitOfWork | None = None
    if include_service:
        unit_of_work = MemoryCatalogUnitOfWork()
        authorizer = ProjectOwnerSourceGovernanceAuthorizer(
            owner_issuer=OWNER_ISSUER,
            owner_subject=OWNER_SUBJECT,
        )
        app.state.opportunity_validation_profile_service = ManageOpportunityValidationProfiles(
            unit_of_work,
            authorizer,
        )
        app.state.opportunity_validation_profile_list_service = ListOpportunityValidationProfiles(
            unit_of_work,
            authorizer,
        )
        app.state.opportunity_validation_profile_history_service = (
            ListOpportunityValidationProfileHistory(unit_of_work, authorizer)
        )
    return app, unit_of_work


async def request(
    app: FastAPI,
    method: str,
    path: str,
    *,
    token: str = "owner-token",
    body: dict[str, object] | None = None,
) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        return await client.request(
            method,
            path,
            headers={"Authorization": f"Bearer {token}"},
            json=body,
        )


def profile_body(
    *,
    category: str = "scholarship",
    profile_version: str = "scholarship-v1",
    context_key: str = "general",
) -> dict[str, object]:
    return {
        "category": category,
        "profile_version": profile_version,
        "context_key": context_key,
        "required_fields": ["opportunity.title", "application.url"],
        "critical_fields": ["opportunity.title"],
        "change_reason": "Initial proposed rule profile for owner review.",
    }


@pytest.mark.asyncio
async def test_owner_can_create_submit_approve_list_and_read_profile_history() -> None:
    app, unit_of_work = make_app()
    create = await request(
        app,
        "POST",
        "/api/v1/admin/opportunity-validation-profiles",
        body=profile_body(),
    )

    assert create.status_code == 201
    draft = create.json()
    profile_id = draft["profile_id"]
    assert draft["revision"] == 1
    assert draft["status"] == "DRAFT"
    assert draft["required_fields"] == ["opportunity.title", "application.url"]
    assert draft["critical_fields"] == ["opportunity.title"]
    assert draft["reviewed_at"] is None

    submitted = await request(
        app,
        "POST",
        f"/api/v1/admin/opportunity-validation-profiles/{profile_id}/submit-for-review",
        body={"change_reason": "The proposed profile is ready for owner review."},
    )
    assert submitted.status_code == 200
    assert submitted.json()["revision"] == 2
    assert submitted.json()["status"] == "IN_REVIEW"

    approved = await request(
        app,
        "POST",
        f"/api/v1/admin/opportunity-validation-profiles/{profile_id}/approve",
        body={"change_reason": "The profile fields and evidence requirements were approved."},
    )
    assert approved.status_code == 200
    assert approved.json()["revision"] == 3
    assert approved.json()["status"] == "APPROVED"
    assert approved.json()["reviewed_at"] is not None

    listing = await request(
        app,
        "GET",
        "/api/v1/admin/opportunity-validation-profiles?category=SCHOLARSHIP&status=APPROVED",
    )
    assert listing.status_code == 200
    assert listing.json()["total_count"] == 1
    assert listing.json()["items"][0]["profile_id"] == profile_id

    history = await request(
        app,
        "GET",
        f"/api/v1/admin/opportunity-validation-profiles/{profile_id}/history",
    )
    assert history.status_code == 200
    assert history.json()["total_count"] == 3
    assert [item["revision"] for item in history.json()["items"]] == [3, 2, 1]
    assert unit_of_work is not None
    assert unit_of_work.commits == 3


@pytest.mark.asyncio
async def test_creation_rejects_critical_field_not_required() -> None:
    app, unit_of_work = make_app()
    body = profile_body()
    body["critical_fields"] = ["eligibility.countries"]

    response = await request(
        app,
        "POST",
        "/api/v1/admin/opportunity-validation-profiles",
        body=body,
    )

    assert response.status_code == 422
    assert unit_of_work is not None
    assert unit_of_work.opportunity_validation_profiles.current == {}


@pytest.mark.asyncio
async def test_non_owner_cannot_list_or_create_profiles() -> None:
    app, unit_of_work = make_app()

    listing = await request(
        app,
        "GET",
        "/api/v1/admin/opportunity-validation-profiles",
        token="non-owner-token",
    )
    creation = await request(
        app,
        "POST",
        "/api/v1/admin/opportunity-validation-profiles",
        token="non-owner-token",
        body=profile_body(),
    )

    assert listing.status_code == 403
    assert creation.status_code == 403
    assert unit_of_work is not None
    assert unit_of_work.opportunity_validation_profiles.current == {}


@pytest.mark.asyncio
async def test_approval_cannot_skip_review_and_keeps_draft_unchanged() -> None:
    app, unit_of_work = make_app()
    draft = await request(
        app,
        "POST",
        "/api/v1/admin/opportunity-validation-profiles",
        body=profile_body(),
    )
    profile_id = draft.json()["profile_id"]

    response = await request(
        app,
        "POST",
        f"/api/v1/admin/opportunity-validation-profiles/{profile_id}/approve",
        body={"change_reason": "Attempt to approve without a review submission."},
    )

    assert response.status_code == 422
    assert unit_of_work is not None
    current = next(iter(unit_of_work.opportunity_validation_profiles.current.values()))
    assert current.revision == 1
    assert current.status is OpportunityValidationProfileStatus.DRAFT
    assert unit_of_work.rollbacks == 1


@pytest.mark.asyncio
async def test_missing_profile_history_returns_not_found() -> None:
    app, _ = make_app()
    response = await request(
        app,
        "GET",
        f"/api/v1/admin/opportunity-validation-profiles/{uuid4()}/history",
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_profile_routes_fail_closed_when_services_are_not_installed() -> None:
    app, _ = make_app(include_service=False)

    for method, path, body in (
        ("GET", "/api/v1/admin/opportunity-validation-profiles", None),
        ("POST", "/api/v1/admin/opportunity-validation-profiles", profile_body()),
    ):
        response = await request(app, method, path, body=body)
        assert response.status_code == 503


@pytest.mark.asyncio
async def test_retire_endpoint_preserves_approved_revision_history() -> None:
    app, _ = make_app()
    draft = await request(
        app,
        "POST",
        "/api/v1/admin/opportunity-validation-profiles",
        body=profile_body(),
    )
    profile_id = draft.json()["profile_id"]
    for action, reason in (
        ("submit-for-review", "Submit for review."),
        ("approve", "Approve reviewed profile."),
    ):
        response = await request(
            app,
            "POST",
            f"/api/v1/admin/opportunity-validation-profiles/{profile_id}/{action}",
            body={"change_reason": reason},
        )
        assert response.status_code == 200

    retired = await request(
        app,
        "POST",
        f"/api/v1/admin/opportunity-validation-profiles/{profile_id}/retire",
        body={"change_reason": "This profile is superseded."},
    )

    assert retired.status_code == 200
    assert retired.json()["revision"] == 4
    assert retired.json()["status"] == "RETIRED"
    history = await request(
        app,
        "GET",
        f"/api/v1/admin/opportunity-validation-profiles/{profile_id}/history",
    )
    assert history.status_code == 200
    assert [item["status"] for item in history.json()["items"]] == [
        "RETIRED",
        "APPROVED",
        "IN_REVIEW",
        "DRAFT",
    ]


@pytest.mark.asyncio
async def test_duplicate_field_paths_are_rejected_at_http_boundary() -> None:
    app, _ = make_app()
    body = profile_body()
    body["required_fields"] = ["opportunity.title", "opportunity.title"]

    response = await request(
        app,
        "POST",
        "/api/v1/admin/opportunity-validation-profiles",
        body=body,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_profile_history_requires_owner_permission() -> None:
    app, _ = make_app()
    response = await request(
        app,
        "GET",
        f"/api/v1/admin/opportunity-validation-profiles/{uuid4()}/history",
        token="non-owner-token",
    )
    assert response.status_code == 403
