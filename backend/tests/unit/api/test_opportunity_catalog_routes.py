"""HTTP contract tests for the public, governance-gated opportunity catalog."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Self

import httpx
import pytest
from fastapi import FastAPI

from opportunity_agent.api.dependencies.opportunity_catalog import (
    matches_opportunity_catalog_service_token,
)
from opportunity_agent.api.v1.opportunities import opportunity_catalog_router
from opportunity_agent.application.use_cases.source_item_catalog import ListSourceItems
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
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
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance

NOW = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)


def test_service_token_comparison_rejects_non_ascii_credentials() -> None:
    assert (
        matches_opportunity_catalog_service_token("valid-token-value", "valid-token-value") is True
    )
    assert (
        matches_opportunity_catalog_service_token("non-ascii-é-token", "non-ascii-é-token") is False
    )


def authorization_revision(
    source_id: EntityId,
    *,
    operation: SourceOperation = SourceOperation.REDISTRIBUTE_CONTENT,
    governance_status: GovernanceStatus = GovernanceStatus.APPROVED,
) -> SourceAuthorizationRevision:
    """Create a versioned permission fixture for the catalog's exact display scope."""
    authorization = SourceAuthorization(
        source_id=source_id,
        source_name="Grants.gov public API",
        governance_status=GovernanceStatus.REVIEW_REQUIRED,
    )
    if governance_status is GovernanceStatus.APPROVED:
        authorization = authorization.approve(
            scope=ApprovedScope(
                uses=frozenset(
                    {
                        ApprovedUse(
                            access_method=SourceAccessMethod.OFFICIAL_API,
                            operation=operation,
                            content_type="application/json",
                            purpose="opportunity_discovery",
                        )
                    }
                )
            ),
            policy_reference="https://www.grants.gov/api/terms-conditions",
            policy_version="2026-12",
            reviewed_at=NOW,
            review_due_at=NOW + timedelta(days=30),
        )
    return SourceAuthorizationRevision(
        authorization=authorization,
        version=2 if governance_status is GovernanceStatus.APPROVED else 1,
        recorded_at=NOW,
        decided_by="test-owner",
        change_reason="Isolated catalog route test fixture.",
    )


def source_item(source_id: EntityId, external_id: str) -> SourceItem:
    identity = SourceIdentity(
        source_id=source_id,
        external_item_id=external_id,
        canonical_url=f"https://www.grants.gov/search-results-detail/{external_id}",
    )
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id="grants-gov-api-v1",
        original_url=identity.canonical_url or "",
        retrieved_at=NOW,
    )
    return SourceItem.create(
        identity=identity,
        provenance=provenance,
        content_fingerprint=(external_id.encode().hex() + "0" * 64)[:64],
        title=f"Research Fellowship {external_id}",
        snippet=json.dumps(
            {
                "applicant_types": ["Individual"],
                "eligibility_text": "International individual applicants may apply.",
                "award_floor": "$5,000",
                "required_attribution": "Fixture source attribution notice.",
            }
        ),
        author_label="National Endowment for the Arts",
        content_type="application/json",
        published_at=NOW - timedelta(days=2),
        source_updated_at=NOW - timedelta(days=1),
    )


class MemoryAuthorizationRepository:
    def __init__(self, revision: SourceAuthorizationRevision) -> None:
        self.revision = revision

    async def get_current(self, source_id: EntityId):
        assert source_id == self.revision.authorization.source_id
        return self.revision


class MemoryOperationalStateRepository:
    async def get_current(self, source_id: EntityId):
        return SimpleNamespace(status=OperationalStatus.ENABLED)


class MemorySourceItemRepository:
    def __init__(self, rows: tuple[SourceItem, ...]) -> None:
        self.rows = rows
        self.read_calls: list[dict[str, object]] = []

    async def list_current_by_sources(
        self,
        source_ids: tuple[EntityId, ...],
        *,
        limit: int,
        offset: int,
        search: str | None = None,
    ) -> tuple[SourceItem, ...]:
        self.read_calls.append(
            {"source_ids": source_ids, "limit": limit, "offset": offset, "search": search}
        )
        return self.rows[offset : offset + limit]

    async def get_current(self, source_item_id: EntityId, *, for_update: bool = False):
        del for_update
        return next((row for row in self.rows if row.source_item_id == source_item_id), None)


class MemoryCatalogUnitOfWork:
    """Minimal transaction boundary around in-memory governance and source records."""

    def __init__(
        self,
        revision: SourceAuthorizationRevision,
        rows: tuple[SourceItem, ...],
    ) -> None:
        self.source_authorizations = MemoryAuthorizationRepository(revision)
        self.source_operational_states = MemoryOperationalStateRepository()
        self.source_items = MemorySourceItemRepository(rows)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


async def call_catalog(
    app: FastAPI,
    path: str,
    *,
    service_token: str | None = None,
) -> httpx.Response:
    headers = {"Accept": "application/json"}
    if service_token is not None:
        headers["Authorization"] = f"Bearer {service_token}"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        return await client.get(path, headers=headers)


def make_app(
    *,
    revision: SourceAuthorizationRevision | None = None,
    rows: tuple[SourceItem, ...] = (),
    include_service: bool = True,
    service_token: str | None = None,
    configure_service_auth: bool = True,
) -> tuple[FastAPI, MemoryCatalogUnitOfWork | None]:
    app = FastAPI()
    app.include_router(opportunity_catalog_router)
    source_id = revision.authorization.source_id if revision is not None else new_entity_id()
    app.state.opportunity_catalog_source_ids = (source_id,)
    if configure_service_auth:
        app.state.opportunity_catalog_service_token = service_token
    unit_of_work = (
        MemoryCatalogUnitOfWork(revision, rows)
        if include_service and revision is not None
        else None
    )
    if unit_of_work is not None:
        app.state.opportunity_catalog_service = ListSourceItems(unit_of_work)
    return app, unit_of_work


@pytest.mark.asyncio
async def test_catalog_item_route_returns_exact_current_item_after_source_approval() -> None:
    source_id = new_entity_id()
    revision = authorization_revision(source_id)
    item = source_item(source_id, "364366")
    app, unit_of_work = make_app(revision=revision, rows=(item,))

    response = await call_catalog(
        app,
        f"/api/v1/opportunities/by-id/{item.source_item_id}",
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["source_item_id"] == str(item.source_item_id)
    assert payload["source_id"] == str(source_id)
    assert payload["publication_url"] == item.identity.canonical_url
    assert payload["attribution"] == "Fixture source attribution notice."
    assert unit_of_work is not None


@pytest.mark.asyncio
async def test_catalog_item_route_does_not_expose_items_from_unconfigured_sources() -> None:
    configured_source_id = new_entity_id()
    other_source_id = new_entity_id()
    revision = authorization_revision(configured_source_id)
    item = source_item(other_source_id, "364367")
    app, _ = make_app(revision=revision, rows=(item,))

    response = await call_catalog(
        app,
        f"/api/v1/opportunities/by-id/{item.source_item_id}",
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_catalog_route_returns_strict_public_contract_after_approval() -> None:
    source_id = new_entity_id()
    revision = authorization_revision(source_id)
    rows = (source_item(source_id, "364364"), source_item(source_id, "364365"))
    app, unit_of_work = make_app(revision=revision, rows=rows)

    response = await call_catalog(app, "/api/v1/opportunities?limit=1&offset=0&q=research")

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"items", "limit", "offset", "has_more"}
    assert payload["limit"] == 1
    assert payload["offset"] == 0
    assert payload["has_more"] is True
    assert len(payload["items"]) == 1
    item = payload["items"][0]
    assert item["external_id"] == "364364"
    assert item["attribution"] == "Fixture source attribution notice."
    assert set(item["classification"]["evidence"][0]) == {"field", "explanation"}
    assert unit_of_work is not None
    assert unit_of_work.source_items.read_calls == [
        {"source_ids": (source_id,), "limit": 2, "offset": 0, "search": "research"}
    ]


@pytest.mark.asyncio
async def test_catalog_route_denies_display_without_redistribution_permission() -> None:
    source_id = new_entity_id()
    revision = authorization_revision(source_id, operation=SourceOperation.ANALYZE_CONTENT)
    app, unit_of_work = make_app(revision=revision, rows=(source_item(source_id, "364364"),))

    response = await call_catalog(app, "/api/v1/opportunities")

    assert response.status_code == 403
    assert response.json()["detail"] == "The source is not currently approved for display."
    assert unit_of_work is not None
    assert unit_of_work.source_items.read_calls == []


@pytest.mark.asyncio
async def test_catalog_route_returns_503_when_service_is_not_configured() -> None:
    app, _ = make_app(include_service=False)

    response = await call_catalog(app, "/api/v1/opportunities")

    assert response.status_code == 503


@pytest.mark.asyncio
async def test_catalog_route_fails_closed_when_service_auth_bootstrap_is_missing() -> None:
    source_id = new_entity_id()
    revision = authorization_revision(source_id)
    app, unit_of_work = make_app(
        revision=revision,
        rows=(source_item(source_id, "364364"),),
        configure_service_auth=False,
    )

    response = await call_catalog(app, "/api/v1/opportunities")

    assert response.status_code == 503
    assert unit_of_work is not None
    assert unit_of_work.source_items.read_calls == []


@pytest.mark.asyncio
async def test_catalog_route_validates_public_pagination_limits() -> None:
    source_id = new_entity_id()
    revision = authorization_revision(source_id)
    app, _ = make_app(revision=revision, rows=(source_item(source_id, "364364"),))

    too_many = await call_catalog(app, "/api/v1/opportunities?limit=51")
    negative_offset = await call_catalog(app, "/api/v1/opportunities?offset=-1")
    oversized_search = await call_catalog(app, f"/api/v1/opportunities?q={'x' * 121}")

    assert too_many.status_code == 422
    assert negative_offset.status_code == 422
    assert oversized_search.status_code == 422


@pytest.mark.asyncio
async def test_catalog_route_requires_configured_service_bearer_before_reading_data() -> None:
    source_id = new_entity_id()
    revision = authorization_revision(source_id)
    app, unit_of_work = make_app(
        revision=revision,
        rows=(source_item(source_id, "364364"),),
        service_token="s3rvice-" + "0123456789abcdef" * 3,
    )

    missing = await call_catalog(app, "/api/v1/opportunities")
    invalid = await call_catalog(
        app,
        "/api/v1/opportunities",
        service_token="wrong-" + "0123456789abcdef" * 3,
    )

    assert missing.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"
    assert invalid.status_code == 401
    assert unit_of_work is not None
    assert unit_of_work.source_items.read_calls == []


@pytest.mark.asyncio
async def test_catalog_route_accepts_the_configured_service_bearer() -> None:
    source_id = new_entity_id()
    revision = authorization_revision(source_id)
    token = "s3rvice-" + "0123456789abcdef" * 3
    app, unit_of_work = make_app(
        revision=revision,
        rows=(source_item(source_id, "364364"),),
        service_token=token,
    )

    response = await call_catalog(
        app,
        "/api/v1/opportunities",
        service_token=token,
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert unit_of_work is not None
    assert unit_of_work.source_items.read_calls


@pytest.mark.asyncio
async def test_catalog_route_fails_closed_when_source_attribution_is_missing() -> None:
    source_id = new_entity_id()
    revision = authorization_revision(source_id)
    original = source_item(source_id, "364366")
    item = replace(
        original,
        snippet=json.dumps({"applicant_types": ["Individual"]}),
    )
    app, _ = make_app(revision=revision, rows=(item,))

    response = await call_catalog(app, "/api/v1/opportunities")

    assert response.status_code == 500
    assert "attribution" in response.json()["detail"]


def edx_authorization_revision(source_id: EntityId) -> SourceAuthorizationRevision:
    authorization = SourceAuthorization(
        source_id=source_id,
        source_name="edX Course Catalog API",
        governance_status=GovernanceStatus.REVIEW_REQUIRED,
    ).approve(
        scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.OFFICIAL_API,
                        operation=SourceOperation.DISCOVER,
                        content_type="application/json",
                        purpose="course_catalog_discovery",
                    ),
                    ApprovedUse(
                        access_method=SourceAccessMethod.OFFICIAL_API,
                        operation=SourceOperation.STORE_CONTENT,
                        content_type="application/json",
                        purpose="course_catalog_discovery",
                    ),
                    ApprovedUse(
                        access_method=SourceAccessMethod.OFFICIAL_API,
                        operation=SourceOperation.REDISTRIBUTE_CONTENT,
                        content_type="application/json",
                        purpose="opportunity_discovery",
                    ),
                }
            )
        ),
        policy_reference="https://www.edx.org/edx-terms-service",
        policy_version="2026-12-10",
        reviewed_at=NOW,
        review_due_at=NOW + timedelta(days=30),
    )
    return SourceAuthorizationRevision(
        authorization=authorization,
        version=2,
        recorded_at=NOW,
        decided_by="test-owner",
        change_reason="Approved edX API test fixture.",
    )


def edx_source_item(source_id: EntityId) -> SourceItem:
    url = "https://www.edx.org/learn/data-science/example-data-science-course"
    identity = SourceIdentity(
        source_id=source_id,
        external_item_id="course-v1:Example+DataScience+2027",
        canonical_url=url,
    )
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id="edx-course-catalog-api-v1",
        original_url=url,
        retrieved_at=NOW,
    )
    return SourceItem.create(
        identity=identity,
        provenance=provenance,
        content_fingerprint="e" * 64,
        title="Introduction to Data Science",
        snippet=json.dumps(
            {
                "provider": "edX",
                "collection": "learning_courses",
                "organizations": ["Example University"],
                "subjects": ["Data Science", "Statistics"],
                "level": "introductory",
                "official_course_url": url,
                "required_attribution": "Source : edX. Consulter la fiche officielle edX.",
                "course_runs": [],
            }
        ),
        author_label="Example University",
        content_type="application/json",
        published_at=NOW - timedelta(days=1),
        source_updated_at=NOW - timedelta(hours=1),
    )


class MemoryEdXDiscoveryService:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []
        self.pages = [
            SimpleNamespace(
                discovery=SimpleNamespace(
                    items=(),
                    pagination=SimpleNamespace(next_start_record_num=50),
                )
            ),
            SimpleNamespace(
                discovery=SimpleNamespace(
                    items=(object(),),
                    pagination=SimpleNamespace(next_start_record_num=0),
                )
            ),
        ]

    async def discover(self, **kwargs):
        self.calls.append(kwargs)
        return self.pages[min(len(self.calls) - 1, len(self.pages) - 1)]


async def call_edx_discovery(
    app: FastAPI,
    *,
    payload: dict[str, object],
    service_token: str = "edx-test-service-token",
) -> httpx.Response:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        return await client.post(
            "/api/v1/opportunities/edx/discover",
            json=payload,
            headers={"Authorization": f"Bearer {service_token}"},
        )


@pytest.mark.asyncio
async def test_edx_discovery_route_is_user_triggered_bounded_and_governed() -> None:
    source_id = new_entity_id()
    revision = edx_authorization_revision(source_id)
    row = edx_source_item(source_id)
    unit_of_work = MemoryCatalogUnitOfWork(revision, (row,))
    discovery_service = MemoryEdXDiscoveryService()

    app = FastAPI()
    app.include_router(opportunity_catalog_router)
    app.state.opportunity_catalog_source_ids = (source_id,)
    app.state.opportunity_catalog_service = ListSourceItems(unit_of_work)
    app.state.opportunity_catalog_service_token = "edx-test-service-token"
    app.state.source_connector_settings = SimpleNamespace(
        edx_course_catalog=SimpleNamespace(
            source_id=source_id,
            max_results_per_discovery=50,
        )
    )
    app.state.edx_course_discovery_service = discovery_service

    response = await call_edx_discovery(
        app,
        payload={"query": "data science", "limit": 10},
    )

    assert response.status_code == 200
    assert response.headers["x-edx-discovery-pages"] == "2"
    assert response.headers["x-edx-discovery-matched"] == "1"
    assert response.headers["x-edx-discovery-truncated"] == "false"
    assert len(discovery_service.calls) == 2
    assert all(call["source_id"] == source_id for call in discovery_service.calls)
    assert all(call["purpose"] == "course_catalog_discovery" for call in discovery_service.calls)
    assert all(call["keyword"] == "data science" for call in discovery_service.calls)
    payload = response.json()
    assert payload["items"][0]["title"] == "Introduction to Data Science"
    assert payload["items"][0]["metadata"]["provider"] == "edX"
    assert payload["items"][0]["classification"]["opportunity_type"] == "LEARNING_RESOURCE"
    assert payload["items"][0]["attribution"].startswith("Source : edX")


@pytest.mark.asyncio
async def test_edx_discovery_route_fails_closed_when_catalog_credentials_are_not_configured() -> (
    None
):
    app = FastAPI()
    app.include_router(opportunity_catalog_router)
    app.state.opportunity_catalog_service_token = "edx-test-service-token"
    app.state.source_connector_settings = SimpleNamespace(edx_course_catalog=None)

    response = await call_edx_discovery(
        app,
        payload={"query": "data science"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == ("The approved edX Course Catalog API is not configured.")


@pytest.mark.asyncio
async def test_edx_discovery_route_requires_the_internal_service_token() -> None:
    app = FastAPI()
    app.include_router(opportunity_catalog_router)
    app.state.opportunity_catalog_service_token = "edx-test-service-token"

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/opportunities/edx/discover",
            json={"query": "data science"},
        )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_edx_discovery_route_validates_short_queries() -> None:
    app = FastAPI()
    app.include_router(opportunity_catalog_router)
    app.state.opportunity_catalog_service_token = "edx-test-service-token"

    response = await call_edx_discovery(app, payload={"query": "x"})

    assert response.status_code == 422
