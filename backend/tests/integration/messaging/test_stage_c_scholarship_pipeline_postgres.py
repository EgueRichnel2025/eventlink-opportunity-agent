"""End-to-end PostgreSQL coverage for the scholarship-only Stage C worker pipeline."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from typing import cast

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from opportunity_agent.application.contracts.connectors.source_connector import (
    ConnectorDiscoveryRequest,
    ConnectorDiscoveryResult,
)
from opportunity_agent.configuration import ValidationEngineRolloutSettings
from opportunity_agent.connectors.static_source_connector_registry import (
    StaticSourceConnectorRegistry,
)
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.entities.source_operational_state import (
    SourceOperationalState,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.authoritative_field_grant import (
    AuthoritativeFieldGrant,
    FieldAuthorityBasis,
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
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)
from opportunity_agent.domain.validation.entities.opportunity_validation_rule_set import (
    OpportunityValidationRuleSet,
)
from opportunity_agent.messaging.source_connector_task_service import SourceConnectorTaskService
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.transactions.catalog_unit_of_work import (
    SqlAlchemyCatalogUnitOfWork,
)

_CONNECTOR_ID = "grants-gov-api-v1"
_CONTENT_TYPE = "application/json"
_PURPOSE = "opportunity_discovery"
_PROFILE_VERSION = "scholarship-general-v1"


class ControlledGrantsGovConnector:
    """A deterministic Grants.gov-shaped source; no HTTP or external service is used."""

    connector_id = _CONNECTOR_ID
    access_method = SourceAccessMethod.OFFICIAL_API
    content_type = _CONTENT_TYPE
    supports_keyword_discovery = True
    health_operation = SourceOperation.DISCOVER
    health_purpose = _PURPOSE
    discovery_required_operations = (SourceOperation.FETCH_DETAILS,)

    def __init__(self, source_id: EntityId, items: tuple[SourceItem, ...]) -> None:
        self._source_id = source_id
        self._items = items
        self.discovered = False

    @property
    def source_id(self) -> EntityId:
        return self._source_id

    def discovery_cursor_key(self, request: ConnectorDiscoveryRequest) -> None:
        return None

    async def discover(self, request: ConnectorDiscoveryRequest) -> ConnectorDiscoveryResult:
        assert request.limit >= len(self._items)
        self.discovered = True
        return ConnectorDiscoveryResult(
            source_id=self._source_id,
            retrieved_at=datetime.now(UTC),
            content_type=self.content_type,
            bytes_received=sum(len(item.snippet or "") for item in self._items),
            items=self._items,
        )

    async def aclose(self) -> None:
        return None


def _source_item(
    source_id: EntityId,
    *,
    external_id: str,
    opportunity_number: str,
) -> SourceItem:
    now = datetime.now(UTC)
    url = f"https://www.grants.gov/search-results-detail/{external_id}"
    metadata = {
        "opportunity_number": opportunity_number,
        "agency_name": "Controlled Stage C Test Agency",
        "opportunity_status": "posted",
        "applicant_types": ["Individuals"],
        "eligibility_text": "Graduate students may apply.",
        # Deadline and award amounts are intentionally absent: the approved profile
        # requires only an explicit, authoritative opportunity title.
        "close_date": None,
        "award_floor": None,
        "award_ceiling": None,
    }
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id=_CONNECTOR_ID,
        original_url=url,
        retrieved_at=now,
    )
    return SourceItem.create(
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id=external_id,
            canonical_url=url,
        ),
        provenance=provenance,
        content_fingerprint=hashlib.sha256(external_id.encode()).hexdigest(),
        title="Scholarship for Graduate Students — Stage C Controlled Test",
        snippet=json.dumps(metadata, sort_keys=True, separators=(",", ":")),
        content_type=_CONTENT_TYPE,
    )


def _approved_scope() -> ApprovedScope:
    return ApprovedScope(
        uses=frozenset(
            ApprovedUse(
                access_method=SourceAccessMethod.OFFICIAL_API,
                operation=operation,
                content_type=_CONTENT_TYPE,
                purpose=_PURPOSE,
            )
            for operation in (
                SourceOperation.DISCOVER,
                SourceOperation.FETCH_DETAILS,
                SourceOperation.STORE_CONTENT,
                SourceOperation.ANALYZE_CONTENT,
            )
        )
    )


def _authority_grants(*, include_title: bool) -> frozenset[AuthoritativeFieldGrant]:
    paths = {"opportunity.identifier"}
    if include_title:
        paths.add("opportunity.title")
    return frozenset(
        AuthoritativeFieldGrant(
            category="scholarship",
            field_path=path,
            basis=FieldAuthorityBasis.OFFICIAL_ORGANIZER_OR_PROGRAM,
            basis_reference="https://www.grants.gov/",
        )
        for path in paths
    )


async def _seed_profile(session_factory) -> OpportunityValidationProfileRevision:
    base = datetime.now(UTC) - timedelta(minutes=2)
    draft = OpportunityValidationProfileRevision.create_draft(
        rule_set=OpportunityValidationRuleSet(
            category="scholarship",
            version=_PROFILE_VERSION,
            required_fields=("opportunity.title",),
            critical_fields=("opportunity.title",),
        ),
        context_key="general",
        at=base,
        actor_reference="stage-c-integration-test-owner",
        reason="Create isolated scholarship profile for the Stage C end-to-end test.",
    )
    submitted = draft.submit_for_review(
        at=base + timedelta(seconds=1),
        actor_reference="stage-c-integration-test-owner",
        reason="Submit isolated scholarship profile for review.",
    )
    approved = submitted.approve(
        at=base + timedelta(seconds=2),
        actor_reference="stage-c-integration-test-owner",
        reason="Approve isolated scholarship profile for the Stage C end-to-end test.",
    )
    async with SqlAlchemyCatalogUnitOfWork(session_factory) as transaction:
        await transaction.opportunity_validation_profiles.add_initial(draft)
        await transaction.opportunity_validation_profiles.add_revision(
            submitted,
            expected_previous_revision=draft.revision,
        )
        await transaction.opportunity_validation_profiles.add_revision(
            approved,
            expected_previous_revision=submitted.revision,
        )
        await transaction.commit()
    return approved


async def _seed_source(
    session_factory,
    *,
    source_id: EntityId,
    source_name: str,
    include_title_authority: bool,
) -> None:
    base = datetime.now(UTC) - timedelta(minutes=1)
    registered = SourceAuthorization(
        source_id=source_id,
        source_name=source_name,
        governance_status=GovernanceStatus.REVIEW_REQUIRED,
    )
    registered_revision = SourceAuthorizationRevision(
        authorization=registered,
        version=1,
        recorded_at=base,
        decided_by="stage-c-integration-test-owner",
        change_reason="Register a controlled source for the isolated Stage C test.",
    )
    approved = registered.approve(
        scope=_approved_scope(),
        policy_reference="https://www.grants.gov/",
        policy_version="controlled-stage-c-test-v1",
        reviewed_at=base + timedelta(seconds=1),
        authoritative_fields=_authority_grants(include_title=include_title_authority),
    )
    approved_revision = SourceAuthorizationRevision(
        authorization=approved,
        version=2,
        recorded_at=base + timedelta(seconds=1),
        decided_by="stage-c-integration-test-owner",
        change_reason="Approve the controlled source scope and exact test field authorities.",
    )
    async with SqlAlchemyCatalogUnitOfWork(session_factory) as transaction:
        await transaction.source_authorizations.add_initial(registered_revision)
        await transaction.source_authorizations.add_revision(
            approved_revision,
            expected_previous_version=registered_revision.version,
        )
        await transaction.source_operational_states.add_initial(
            SourceOperationalState(
                source_id=source_id,
                status=OperationalStatus.ENABLED,
                version=1,
                observed_at=base + timedelta(seconds=2),
                observed_by="controlled-stage-c-test",
                change_reason="The deterministic fake connector is ready for isolated discovery.",
            )
        )
        await transaction.commit()


@pytest.mark.asyncio
async def test_scholarship_stage_c_discovery_validation_dedup_and_projection() -> None:
    """Exercise real discovery/application/persistence workflows against isolated PostgreSQL."""
    database_url = os.environ.get("EVENTLINK_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set EVENTLINK_TEST_DATABASE_URL to the dedicated Stage C test database.")
    url = make_url(database_url)
    if url.database != "eventlink_stage_c_test" or not url.database.endswith("_test"):
        pytest.fail("This destructive end-to-end test requires eventlink_stage_c_test only.")
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    if url.drivername != "postgresql+psycopg":
        pytest.fail("Stage C PostgreSQL integration tests require Psycopg 3.")

    engine = create_postgres_async_engine(url)
    session_factory = create_async_session_factory(engine)
    try:
        # This test owns the explicitly named, disposable Stage C database. Reset only
        # that database so reruns are deterministic; never point this at the live DB.
        async with engine.begin() as connection:
            result = await connection.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
                )
            )
            table_names = [row[0] for row in result.fetchall()]
            if table_names:
                quoted = ", ".join('"' + name.replace('"', '""') + '"' for name in table_names)
                await connection.execute(text(f"TRUNCATE TABLE {quoted} CASCADE"))

        approved_profile = await _seed_profile(session_factory)

        create_and_link_source_id = new_entity_id()
        review_source_id = new_entity_id()
        first_item = _source_item(
            create_and_link_source_id,
            external_id="stage-c-publication-001",
            opportunity_number="STAGE-C-SCHOLARSHIP-001",
        )
        second_item = _source_item(
            create_and_link_source_id,
            external_id="stage-c-publication-002",
            opportunity_number="STAGE-C-SCHOLARSHIP-001",
        )
        review_item = _source_item(
            review_source_id,
            external_id="stage-c-publication-review-001",
            opportunity_number="STAGE-C-SCHOLARSHIP-REVIEW-001",
        )

        await _seed_source(
            session_factory,
            source_id=create_and_link_source_id,
            source_name="Controlled Grants.gov-shaped test source — create and link",
            include_title_authority=True,
        )
        await _seed_source(
            session_factory,
            source_id=review_source_id,
            source_name="Controlled Grants.gov-shaped test source — review path",
            include_title_authority=False,
        )

        create_and_link_connector = ControlledGrantsGovConnector(
            create_and_link_source_id,
            (first_item, second_item),
        )
        review_connector = ControlledGrantsGovConnector(review_source_id, (review_item,))
        registry = StaticSourceConnectorRegistry((create_and_link_connector, review_connector))
        service = SourceConnectorTaskService(
            registry,
            session_factory,
            validation_engine_settings=ValidationEngineRolloutSettings(
                enforced_categories="scholarship",
                context_key="general",
            ),
        )

        create_and_link_result = await service.discover(
            source_id=create_and_link_source_id,
            purpose=_PURPOSE,
            job_id=new_entity_id(),
            limit=10,
            keyword="scholarship",
        )
        review_result = await service.discover(
            source_id=review_source_id,
            purpose=_PURPOSE,
            job_id=new_entity_id(),
            limit=10,
            keyword="scholarship",
        )

        assert create_and_link_connector.discovered
        assert review_connector.discovered
        assert len(create_and_link_result.persisted_items) == 2
        assert len(review_result.persisted_items) == 1
        first_id = create_and_link_result.persisted_items[0].source_item.source_item_id
        second_id = create_and_link_result.persisted_items[1].source_item.source_item_id
        review_id = review_result.persisted_items[0].source_item.source_item_id

        async with engine.connect() as connection:
            validation_rows = (
                (
                    await connection.execute(
                        text(
                            "SELECT source_item_id, status, validation_profile_id, "
                            "validation_profile_revision, validation_profile_version, reasons_json "
                            "FROM source_item_validation_assessments "
                            "ORDER BY source_item_id"
                        )
                    )
                )
                .mappings()
                .all()
            )
            decisions = (
                (
                    await connection.execute(
                        text(
                            "SELECT source_item_id, outcome, selected_opportunity_id, reasons_json "
                            "FROM source_item_deduplication_decisions ORDER BY source_item_id"
                        )
                    )
                )
                .mappings()
                .all()
            )
            canonical_rows = (
                (
                    await connection.execute(
                        text(
                            "SELECT c.opportunity_id, c.current_version, v.title, v.category "
                            "FROM canonical_opportunities c "
                            "JOIN canonical_opportunity_versions v "
                            "ON v.opportunity_id = c.opportunity_id "
                            "AND v.version = c.current_version"
                        )
                    )
                )
                .mappings()
                .all()
            )
            observations = await connection.scalar(
                text("SELECT count(*) FROM source_item_observations")
            )
            assertion_batches = await connection.scalar(
                text("SELECT count(*) FROM source_field_assessments")
            )

        validations_by_id = {row["source_item_id"]: row for row in validation_rows}
        decisions_by_id = {row["source_item_id"]: row for row in decisions}
        assert set(validations_by_id) == {first_id, second_id, review_id}
        assert validations_by_id[first_id]["status"] == "ACCEPTED_FOR_DEDUPLICATION"
        assert validations_by_id[second_id]["status"] == "ACCEPTED_FOR_DEDUPLICATION"
        assert validations_by_id[review_id]["status"] == "NEEDS_REVIEW"
        assert validations_by_id[first_id]["validation_profile_id"] == approved_profile.profile_id
        assert validations_by_id[first_id]["validation_profile_revision"] == 3
        assert validations_by_id[first_id]["validation_profile_version"] == _PROFILE_VERSION
        review_reasons = validations_by_id[review_id]["reasons_json"]
        assert "critical_field_not_authoritative:opportunity.title" in review_reasons

        assert decisions_by_id[first_id]["outcome"] == "CREATE_NEW"
        assert decisions_by_id[second_id]["outcome"] == "LINK_TO_EXISTING"
        assert decisions_by_id[review_id]["outcome"] == "REVIEW_REQUIRED"
        assert decisions_by_id[first_id]["selected_opportunity_id"] is None
        assert decisions_by_id[second_id]["selected_opportunity_id"] is not None
        assert decisions_by_id[review_id]["selected_opportunity_id"] is None

        assert len(canonical_rows) == 1
        canonical = canonical_rows[0]
        assert canonical["category"] == "SCHOLARSHIP"
        assert canonical["current_version"] == 2
        assert "Scholarship for Graduate Students" in canonical["title"]
        assert await _linked_source_count(engine, canonical["opportunity_id"]) == 2
        assert observations == 3
        assert assertion_batches == 39
        assert review_id not in await _canonical_source_ids(engine)

    finally:
        await engine.dispose()


async def _linked_source_count(engine, opportunity_id) -> int:
    async with engine.connect() as connection:
        count = await connection.scalar(
            text(
                "SELECT count(DISTINCT source_item_id) "
                "FROM canonical_opportunity_source_links WHERE opportunity_id = :opportunity_id"
            ),
            {"opportunity_id": opportunity_id},
        )
    return cast(int, count)


async def _canonical_source_ids(engine) -> set[object]:
    async with engine.connect() as connection:
        result = await connection.execute(
            text("SELECT DISTINCT source_item_id FROM canonical_opportunity_source_links")
        )
        return {row[0] for row in result.fetchall()}
