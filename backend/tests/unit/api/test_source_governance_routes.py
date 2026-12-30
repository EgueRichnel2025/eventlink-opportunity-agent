"""HTTP integration tests for the owner-only source governance routes."""

from datetime import UTC, datetime, timedelta
from typing import Self
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI

from opportunity_agent.api.v1.admin import source_governance_router
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import InvalidAccessToken
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.source_governance import (
    ListSourceGovernance,
    ListSourceGovernanceHistory,
    ManageSourceGovernance,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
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


class MemoryAuthorizationRepository:
    """In-memory current/history registry sufficient for route contract tests."""

    def __init__(self, operational_states: dict[EntityId, SourceOperationalState]) -> None:
        self.records: dict[EntityId, list[SourceAuthorizationRevision]] = {}
        self.operational_states = operational_states

    async def get_current(self, source_id: EntityId, *, for_update: bool = False):
        revisions = self.records.get(source_id)
        return revisions[-1] if revisions else None

    async def get_version(self, source_id: EntityId, version: int):
        revisions = self.records.get(source_id, [])
        return next((item for item in revisions if item.version == version), None)

    async def list_current_page(
        self,
        *,
        status,
        limit: int,
        offset: int,
        search=None,
        review_due_before=None,
        operational_status=None,
        operational_observed_before=None,
    ):
        revisions = tuple(
            items[-1]
            for items in self.records.values()
            if items
            and (status is None or items[-1].authorization.governance_status is status)
            and (
                search is None
                or search.casefold() in items[-1].authorization.source_name.casefold()
            )
            and (
                review_due_before is None
                or (
                    items[-1].authorization.review_due_at is not None
                    and items[-1].authorization.review_due_at <= review_due_before
                )
            )
            and (
                operational_status is None
                or (
                    items[-1].authorization.source_id in self.operational_states
                    and self.operational_states[items[-1].authorization.source_id].status
                    is operational_status
                )
            )
            and (
                operational_observed_before is None
                or (
                    items[-1].authorization.source_id in self.operational_states
                    and self.operational_states[items[-1].authorization.source_id].observed_at
                    <= operational_observed_before
                )
            )
        )
        revisions = tuple(sorted(revisions, key=lambda item: str(item.authorization.source_id)))
        return revisions[offset : offset + limit], len(revisions)

    async def list_versions(self, source_id: EntityId, *, limit: int, offset: int):
        revisions = tuple(reversed(self.records.get(source_id, [])))
        return revisions[offset : offset + limit], len(revisions)

    async def add_initial(self, revision: SourceAuthorizationRevision) -> None:
        source_id = revision.authorization.source_id
        if source_id in self.records:
            raise RuntimeError("duplicate source")
        self.records[source_id] = [revision]

    async def add_revision(
        self,
        revision: SourceAuthorizationRevision,
        *,
        expected_previous_version: int,
    ) -> None:
        source_id = revision.authorization.source_id
        revisions = self.records.get(source_id)
        if not revisions or revisions[-1].version != expected_previous_version:
            raise RuntimeError("stale source authorization revision")
        revisions.append(revision)


class MemoryOperationalStateRepository:
    """In-memory latest health observations for source registry route tests."""

    def __init__(self) -> None:
        self.states: dict[EntityId, SourceOperationalState] = {}

    async def get_current_many(self, source_ids):
        return tuple(self.states[source_id] for source_id in source_ids if source_id in self.states)


class MemoryCatalogUnitOfWork:
    """Transaction-compatible unit of work for isolated HTTP tests."""

    def __init__(self) -> None:
        self.source_operational_states = MemoryOperationalStateRepository()
        self.source_authorizations = MemoryAuthorizationRepository(
            self.source_operational_states.states
        )
        self.commits = 0

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None

    async def commit(self) -> None:
        self.commits += 1


def make_app(*, include_service: bool = True) -> tuple[FastAPI, MemoryCatalogUnitOfWork | None]:
    app = FastAPI()
    app.include_router(source_governance_router)
    app.state.access_token_verifier = StubAccessTokenVerifier()
    unit_of_work: MemoryCatalogUnitOfWork | None = None
    if include_service:
        unit_of_work = MemoryCatalogUnitOfWork()
        authorizer = ProjectOwnerSourceGovernanceAuthorizer(
            owner_issuer=OWNER_ISSUER,
            owner_subject=OWNER_SUBJECT,
        )
        app.state.source_governance_service = ManageSourceGovernance(
            unit_of_work,
            authorizer,
        )
        app.state.source_governance_list_service = ListSourceGovernance(
            unit_of_work,
            authorizer,
        )
        app.state.source_governance_history_service = ListSourceGovernanceHistory(
            unit_of_work,
            authorizer,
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


@pytest.mark.asyncio
async def test_owner_can_list_current_source_registry_with_status_and_pagination() -> None:
    app, unit_of_work = make_app()
    source_ids: list[UUID] = []
    for source_name in ("First feed", "Second feed", "Third feed"):
        response = await request(
            app,
            "POST",
            "/api/v1/admin/sources",
            body={
                "source_name": source_name,
                "change_reason": "Register for policy review.",
            },
        )
        assert response.status_code == 201
        source_ids.append(UUID(response.json()["source_id"]))

    assert unit_of_work is not None
    unit_of_work.source_operational_states.states[EntityId(source_ids[0])] = SourceOperationalState(
        source_id=EntityId(source_ids[0]),
        status=OperationalStatus.DEGRADED,
        version=2,
        observed_at=datetime.now(UTC),
        observed_by="feed-health-worker",
        change_reason="The feed returned malformed XML.",
    )
    response = await request(
        app,
        "GET",
        "/api/v1/admin/sources?status=REVIEW_REQUIRED&limit=3&offset=0",
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_count"] == 3
    assert payload["limit"] == 3
    assert payload["offset"] == 0
    assert len(payload["items"]) == 3
    assert {item["governance_status"] for item in payload["items"]} == {
        GovernanceStatus.REVIEW_REQUIRED.value
    }
    observed = {item["source_id"]: item["operational_state"] for item in payload["items"]}
    assert observed[str(source_ids[0])]["status"] == OperationalStatus.DEGRADED.value
    assert observed[str(source_ids[0])]["version"] == 2
    assert observed[str(source_ids[1])] is None
    assert observed[str(source_ids[2])] is None


@pytest.mark.asyncio
async def test_source_registry_list_rejects_non_owner() -> None:
    app, _ = make_app()

    response = await request(
        app,
        "GET",
        "/api/v1/admin/sources",
        token="non-owner-token",
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_source_registry_list_returns_503_when_reader_is_not_configured() -> None:
    app, _ = make_app(include_service=False)

    response = await request(app, "GET", "/api/v1/admin/sources")

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_source_registry_list_rejects_invalid_pagination() -> None:
    app, _ = make_app()

    response = await request(app, "GET", "/api/v1/admin/sources?limit=101")
    assert response.status_code == 422

    response = await request(app, "GET", "/api/v1/admin/sources?offset=-1")
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_complete_owner_lifecycle_through_http_routes() -> None:
    app, unit_of_work = make_app()

    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={
            "source_name": "Official opportunity feed",
            "change_reason": "Register for terms and permission review.",
        },
    )
    assert registered.status_code == 201
    registered_body = registered.json()
    assert registered_body["governance_status"] == GovernanceStatus.REVIEW_REQUIRED.value
    assert registered_body["version"] == 1
    assert registered_body["approved_uses"] is None
    assert registered_body["authoritative_fields"] == []
    source_id = UUID(registered_body["source_id"])

    approval = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/approve",
        body={
            "approved_uses": [
                {
                    "access_method": "PUBLIC_FEED",
                    "operation": "DISCOVER",
                    "content_type": "application/rss+xml",
                    "purpose": "opportunity_discovery",
                },
                {
                    "access_method": "PUBLIC_FEED",
                    "operation": "STORE_CONTENT",
                    "content_type": "text/html",
                    "purpose": "opportunity_discovery",
                },
                {
                    "access_method": "PUBLIC_WEB_PAGE",
                    "operation": "FETCH_DETAILS",
                    "content_type": "text/html",
                    "purpose": "opportunity_verification",
                },
            ],
            "approved_hosts": ["OFFICIAL.EXAMPLE.TEST."],
            "authoritative_fields": [
                {
                    "category": "fellowship",
                    "field_path": "opportunity.title",
                    "basis": "OFFICIAL_ORGANIZER_OR_PROGRAM",
                    "basis_reference": "https://official.example.test/organizer",
                }
            ],
            "policy_reference": "https://official.example.test/terms",
            "policy_version": "2026-12",
            "review_due_at": (datetime.now(UTC) + timedelta(days=90)).isoformat(),
            "change_reason": "Public feed terms reviewed; narrow access scope accepted.",
        },
    )
    assert approval.status_code == 200
    approval_body = approval.json()
    assert approval_body["governance_status"] == GovernanceStatus.APPROVED.value
    assert approval_body["version"] == 2
    assert len(approval_body["approved_uses"]) == 3
    assert approval_body["approved_hosts"] == ["official.example.test"]
    assert approval_body["authoritative_fields"] == [
        {
            "category": "fellowship",
            "field_path": "opportunity.title",
            "basis": "OFFICIAL_ORGANIZER_OR_PROGRAM",
            "basis_reference": "https://official.example.test/organizer",
        }
    ]
    assert approval_body["decided_by"] == make_actor().audit_reference

    suspended = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/suspend",
        body={"change_reason": "Pause while revised terms are reviewed."},
    )
    assert suspended.status_code == 200
    assert suspended.json()["governance_status"] == GovernanceStatus.SUSPENDED.value
    assert suspended.json()["version"] == 3
    assert len(suspended.json()["approved_uses"]) == 3
    assert len(suspended.json()["authoritative_fields"]) == 1

    review = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/request-review",
        body={"change_reason": "New terms require another review."},
    )
    assert review.status_code == 200
    assert review.json()["governance_status"] == GovernanceStatus.REVIEW_REQUIRED.value
    assert review.json()["version"] == 4

    rejected = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/reject",
        body={"change_reason": "The new terms prohibit required processing."},
    )
    assert rejected.status_code == 200
    assert rejected.json()["governance_status"] == GovernanceStatus.REJECTED.value
    assert rejected.json()["version"] == 5
    assert unit_of_work is not None
    assert len(unit_of_work.source_authorizations.records[EntityId(source_id)]) == 5

    repeated_rejection = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/reject",
        body={"change_reason": "Repeated rejection must fail."},
    )
    assert repeated_rejection.status_code == 409


@pytest.mark.asyncio
async def test_non_owner_is_forbidden_even_with_a_valid_verified_token() -> None:
    app, _ = make_app()
    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={"source_name": "Source", "change_reason": "Register."},
    )
    source_id = registered.json()["source_id"]

    response = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/suspend",
        token="non-owner-token",
        body={"change_reason": "Unauthorized suspension."},
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "The authenticated principal is not allowed to access or change source governance."
    )


@pytest.mark.asyncio
async def test_invalid_bearer_is_rejected_before_application_service() -> None:
    app, unit_of_work = make_app()

    response = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        token="invalid-token",
        body={"source_name": "Source", "change_reason": "Register."},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert unit_of_work is not None
    assert unit_of_work.source_authorizations.records == {}


@pytest.mark.asyncio
async def test_unknown_source_is_not_found() -> None:
    app, _ = make_app()

    response = await request(
        app,
        "POST",
        "/api/v1/admin/sources/00000000-0000-7000-8000-000000000001/suspend",
        body={"change_reason": "Suspension attempt."},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_malformed_approval_scope_is_rejected_at_http_boundary() -> None:
    app, _ = make_app()
    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={"source_name": "Source", "change_reason": "Register."},
    )
    source_id = registered.json()["source_id"]

    response = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/approve",
        body={
            "approved_uses": [
                {
                    "access_method": "NOT_A_METHOD",
                    "operation": "DISCOVER",
                    "content_type": "application/rss+xml",
                    "purpose": "opportunity_discovery",
                }
            ],
            "policy_reference": "https://official.example.test/terms",
            "policy_version": "2026-12",
            "change_reason": "Invalid scope enum should be rejected.",
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_invalid_authority_reference_is_rejected_at_http_boundary() -> None:
    app, _ = make_app()
    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={"source_name": "Source", "change_reason": "Register."},
    )
    source_id = registered.json()["source_id"]

    response = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/approve",
        body={
            "approved_uses": [
                {
                    "access_method": "OFFICIAL_API",
                    "operation": "ANALYZE_CONTENT",
                    "content_type": "application/json",
                    "purpose": "opportunity_discovery",
                }
            ],
            "authoritative_fields": [
                {
                    "category": "fellowship",
                    "field_path": "opportunity.title",
                    "basis": "RESPONSIBLE_INSTITUTION",
                    "basis_reference": "http://issuer.example/authority",
                }
            ],
            "policy_reference": "https://issuer.example/terms",
            "policy_version": "2026-12",
            "change_reason": "A non-HTTPS authority basis must fail closed.",
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_missing_authentication_service_returns_503() -> None:
    app, _ = make_app()
    app.state.access_token_verifier = None

    response = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={"source_name": "Source", "change_reason": "Register."},
    )

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_missing_governance_service_returns_503() -> None:
    app, _ = make_app(include_service=False)

    response = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={"source_name": "Source", "change_reason": "Register."},
    )

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_web_page_detail_approval_requires_explicit_approved_hosts() -> None:
    app, _ = make_app()
    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={"source_name": "Provider", "change_reason": "Register provider."},
    )
    source_id = registered.json()["source_id"]

    response = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/approve",
        body={
            "approved_uses": [
                {
                    "access_method": "PUBLIC_WEB_PAGE",
                    "operation": "FETCH_DETAILS",
                    "content_type": "text/html",
                    "purpose": "opportunity_verification",
                }
            ],
            "policy_reference": "https://provider.example/terms",
            "policy_version": "2026-12",
            "change_reason": "Attempt approval without an exact host.",
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_source_registry_supports_case_insensitive_name_search() -> None:
    app, _ = make_app()
    for source_name in ("Opportunity Desk", "Other source"):
        response = await request(
            app,
            "POST",
            "/api/v1/admin/sources",
            body={
                "source_name": source_name,
                "change_reason": "Register for policy review.",
            },
        )
        assert response.status_code == 201

    response = await request(
        app,
        "GET",
        "/api/v1/admin/sources?q=opportunity%20DESK",
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_count"] == 1
    assert payload["items"][0]["source_name"] == "Opportunity Desk"


@pytest.mark.asyncio
async def test_source_registry_can_filter_approved_sources_by_review_deadline() -> None:
    app, _ = make_app()
    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={
            "source_name": "Policy-reviewed opportunity feed",
            "change_reason": "Register for policy review.",
        },
    )
    assert registered.status_code == 201
    source_id = registered.json()["source_id"]

    approval = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/approve",
        body={
            "approved_uses": [
                {
                    "access_method": "PUBLIC_FEED",
                    "operation": "DISCOVER",
                    "content_type": "application/rss+xml",
                    "purpose": "opportunity_discovery",
                }
            ],
            "policy_reference": "https://feed.example.test/terms",
            "policy_version": "2026-12",
            "review_due_at": "2027-01-15T00:00:00Z",
            "change_reason": "Reviewed terms for a narrow discovery-only scope.",
        },
    )
    assert approval.status_code == 200

    due_before = await request(
        app,
        "GET",
        "/api/v1/admin/sources?status=APPROVED&q=opportunity&review_due_before=2027-01-31T00%3A00%3A00Z",
    )
    not_due_yet = await request(
        app,
        "GET",
        "/api/v1/admin/sources?status=APPROVED&review_due_before=2027-01-01T00%3A00%3A00Z",
    )

    assert due_before.status_code == 200
    assert due_before.json()["total_count"] == 1
    assert due_before.json()["items"][0]["governance_status"] == GovernanceStatus.APPROVED.value
    assert due_before.json()["items"][0]["review_due_at"] == "2027-01-15T00:00:00Z"
    assert not_due_yet.status_code == 200
    assert not_due_yet.json()["total_count"] == 0


@pytest.mark.asyncio
async def test_source_registry_rejects_naive_review_due_cutoff() -> None:
    app, _ = make_app()

    response = await request(
        app,
        "GET",
        "/api/v1/admin/sources?review_due_before=2027-01-01T00%3A00%3A00",
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_owner_can_list_source_history_newest_first_with_pagination() -> None:
    app, _ = make_app()
    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={
            "source_name": "History source",
            "change_reason": "Initial registration.",
        },
    )
    assert registered.status_code == 201
    source_id = registered.json()["source_id"]

    suspended = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/suspend",
        body={"change_reason": "Pause while reviewing source terms."},
    )
    assert suspended.status_code == 200

    requested_review = await request(
        app,
        "POST",
        f"/api/v1/admin/sources/{source_id}/request-review",
        body={"change_reason": "Updated publisher policy needs review."},
    )
    assert requested_review.status_code == 200

    history = await request(
        app,
        "GET",
        f"/api/v1/admin/sources/{source_id}/history?limit=2&offset=1",
    )

    assert history.status_code == 200
    payload = history.json()
    assert payload["source_id"] == source_id
    assert payload["total_count"] == 3
    assert payload["limit"] == 2
    assert payload["offset"] == 1
    assert [item["version"] for item in payload["items"]] == [2, 1]
    assert [item["governance_status"] for item in payload["items"]] == [
        GovernanceStatus.SUSPENDED.value,
        GovernanceStatus.REVIEW_REQUIRED.value,
    ]
    assert payload["items"][0]["change_reason"] == "Pause while reviewing source terms."


@pytest.mark.asyncio
async def test_source_history_is_forbidden_to_non_owner() -> None:
    app, _ = make_app()
    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={"source_name": "Private audit source", "change_reason": "Register."},
    )
    source_id = registered.json()["source_id"]

    response = await request(
        app,
        "GET",
        f"/api/v1/admin/sources/{source_id}/history",
        token="non-owner-token",
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_source_history_returns_not_found_for_unknown_source() -> None:
    app, _ = make_app()

    response = await request(
        app,
        "GET",
        "/api/v1/admin/sources/00000000-0000-7000-8000-000000000001/history",
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_source_history_returns_503_when_reader_is_not_configured() -> None:
    app, _ = make_app(include_service=False)

    response = await request(
        app,
        "GET",
        "/api/v1/admin/sources/00000000-0000-7000-8000-000000000001/history",
    )

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_source_history_rejects_invalid_pagination() -> None:
    app, _ = make_app()
    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={"source_name": "History pagination", "change_reason": "Register."},
    )
    source_id = registered.json()["source_id"]

    response = await request(
        app,
        "GET",
        f"/api/v1/admin/sources/{source_id}/history?limit=101",
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_source_registry_filters_by_operational_status_without_changing_governance() -> None:
    app, unit_of_work = make_app()
    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={
            "source_name": "Degraded review source",
            "change_reason": "Register source for review.",
        },
    )
    assert registered.status_code == 201
    source_id = EntityId(UUID(registered.json()["source_id"]))
    assert unit_of_work is not None
    unit_of_work.source_operational_states.states[source_id] = SourceOperationalState(
        source_id=source_id,
        status=OperationalStatus.DEGRADED,
        version=2,
        observed_at=datetime.now(UTC),
        observed_by="health-monitor",
        change_reason="The endpoint timed out.",
    )

    filtered = await request(
        app,
        "GET",
        "/api/v1/admin/sources?status=REVIEW_REQUIRED&operational_status=DEGRADED",
    )

    assert filtered.status_code == 200
    payload = filtered.json()
    assert payload["total_count"] == 1
    assert len(payload["items"]) == 1
    assert payload["items"][0]["governance_status"] == GovernanceStatus.REVIEW_REQUIRED.value
    assert payload["items"][0]["operational_state"]["status"] == OperationalStatus.DEGRADED.value


@pytest.mark.asyncio
async def test_source_registry_rejects_unknown_operational_status() -> None:
    app, _ = make_app()

    response = await request(
        app,
        "GET",
        "/api/v1/admin/sources?operational_status=HEALTHY",
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_source_registry_can_find_stale_operational_observations() -> None:
    app, unit_of_work = make_app()
    registered = await request(
        app,
        "POST",
        "/api/v1/admin/sources",
        body={
            "source_name": "Old health observation",
            "change_reason": "Register source for review.",
        },
    )
    assert registered.status_code == 201
    source_id = EntityId(UUID(registered.json()["source_id"]))
    assert unit_of_work is not None
    observed_at = datetime(2026, 12, 20, tzinfo=UTC)
    unit_of_work.source_operational_states.states[source_id] = SourceOperationalState(
        source_id=source_id,
        status=OperationalStatus.ENABLED,
        version=4,
        observed_at=observed_at,
        observed_by="health-monitor",
        change_reason="Last successful check.",
    )

    stale = await request(
        app,
        "GET",
        "/api/v1/admin/sources?operational_observed_before=2026-12-21T00%3A00%3A00Z",
    )
    fresh = await request(
        app,
        "GET",
        "/api/v1/admin/sources?operational_observed_before=2026-12-19T00%3A00%3A00Z",
    )

    assert stale.status_code == 200
    assert stale.json()["total_count"] == 1
    assert stale.json()["items"][0]["operational_state"]["observed_at"] == ("2026-12-20T00:00:00Z")
    assert fresh.status_code == 200
    assert fresh.json()["total_count"] == 0


@pytest.mark.asyncio
async def test_source_registry_rejects_naive_operational_observation_cutoff() -> None:
    app, _ = make_app()

    response = await request(
        app,
        "GET",
        "/api/v1/admin/sources?operational_observed_before=2026-12-25T00%3A00%3A00",
    )

    assert response.status_code == 422
