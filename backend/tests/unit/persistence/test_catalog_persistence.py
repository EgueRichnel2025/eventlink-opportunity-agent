"""Unit tests for source publication and canonical opportunity persistence mappings."""

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import AddConstraint

from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_classification import (
    ClassificationEvidence,
    OpportunityClassification,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_status import (
    OpportunityStatus,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.shared.value_objects.language_code import LanguageCode
from opportunity_agent.domain.source_items.entities.source_item import (
    CompletenessAssessment,
    SourceItem,
)
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.persistence.errors import (
    PersistenceConcurrencyConflict,
    PersistenceMappingError,
    PersistenceResourceNotFound,
    SourceItemIdentityAmbiguity,
    SourceItemIdentityConflict,
)
from opportunity_agent.persistence.models import (
    Base,
    CanonicalOpportunityModel,
    CanonicalOpportunitySourceLinkModel,
    CanonicalOpportunityVersionModel,
    SourceItemModel,
    SourceItemVersionModel,
)
from opportunity_agent.persistence.repositories.catalog import (
    SqlAlchemyCanonicalOpportunityRepository,
    SqlAlchemySourceItemRepository,
    _completeness_from_json,
    _completeness_to_json,
    _opportunity_version_to_model,
    _source_version_to_model,
    canonical_opportunity_from_models,
    source_item_from_models,
)

NOW = datetime(2026, 12, 14, 18, 0, tzinfo=UTC)
FINGERPRINT_A = "a" * 64
FINGERPRINT_B = "b" * 64


def make_source_item(
    *,
    source_id=None,
    external_item_id: str | None = "feed-entry-42",
    url: str = "https://example.org/opportunities/42",
    version: int = 1,
    fingerprint: str | None = FINGERPRINT_A,
) -> SourceItem:
    source_id = source_id or new_entity_id()
    identity = SourceIdentity(
        source_id=source_id,
        external_item_id=external_item_id,
        canonical_url=url,
    )
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id="rss-connector",
        original_url=url,
        retrieved_at=NOW + timedelta(days=version - 1),
        query_id=new_entity_id(),
        job_id=new_entity_id(),
    )
    return SourceItem(
        source_item_id=new_entity_id(),
        identity=identity,
        provenance=provenance,
        content_fingerprint=fingerprint,
        retrieved_at=provenance.retrieved_at,
        version=version,
        title="Opportunity 2027",
        snippet="Applications open",
        normalized_text="Applications open in January.",
        author_label="Organizer",
        raw_content_ref="archive://source-item/42",
        content_type="text/html",
        language=LanguageCode("en-BJ"),
        published_at=date(2026, 11, 30),
        source_updated_at=datetime(2026, 12, 12, 10, 30, tzinfo=UTC),
        completeness=CompletenessAssessment(
            missing_fields=frozenset({"funding_amount"}),
            is_truncated=False,
            limitations=("official page omits the amount",),
        ),
    )


def make_classification() -> OpportunityClassification:
    return OpportunityClassification(
        classifier_version="1.0.0",
        opportunity_type="SCHOLARSHIP",
        target_audience="STUDENTS",
        audience_segments=("undergraduate", "graduate"),
        student_relevance="HIGH",
        student_relevance_score=92,
        international_individual_eligibility="ELIGIBLE",
        international_organization_eligibility="UNKNOWN",
        foreign_components_allowed=False,
        funding_coverage="FULL",
        confidence="HIGH",
        evidence=(
            ClassificationEvidence("funding.instruments", "Official source lists a grant."),
            ClassificationEvidence("eligibility.applicant_types", "Students may apply."),
        ),
    )


def make_opportunity(
    source_item_ids=None, *, classification: OpportunityClassification | None = None
) -> CanonicalOpportunity:
    return CanonicalOpportunity.create(
        title="Opportunity 2027",
        category="scholarship",
        source_item_ids=frozenset(source_item_ids or {new_entity_id()}),
        at=NOW,
        organizer="Organizer",
        description="Applications open.",
        application_deadline=date(2027, 1, 31),
        application_url="https://apply.example.org/opportunity",
        classification=classification,
    )


def source_models(item: SourceItem) -> tuple[SourceItemModel, SourceItemVersionModel]:
    parent = SourceItemModel(
        source_item_id=item.source_item_id,
        source_id=item.identity.source_id,
        external_item_id=item.identity.external_item_id,
        canonical_url=item.identity.canonical_url,
        current_version=item.version,
        created_at=item.retrieved_at,
    )
    version = _source_version_to_model(item)
    return parent, version


def test_metadata_declares_indexes_created_by_historical_migrations() -> None:
    version_indexes = {
        index.name: index
        for index in Base.metadata.tables["canonical_opportunity_versions"].indexes
    }
    cursor_indexes = {
        index.name: index for index in Base.metadata.tables["source_discovery_cursors"].indexes
    }

    trigram = version_indexes["ix_canonical_opportunity_versions_title_trgm"]
    assert trigram.dialect_options["postgresql"]["using"] == "gin"
    assert str(trigram.expressions[0]) == "lower(title)"
    assert trigram.dialect_options["postgresql"]["ops"] == {"lower_title": "gin_trgm_ops"}
    assert "ix_source_discovery_cursors_updated_at" in cursor_indexes


def test_catalog_tables_compile_with_versioned_parent_pointers_and_source_links() -> None:
    dialect = postgresql.dialect()
    expected = {
        "source_items",
        "source_item_versions",
        "source_item_observations",
        "source_authorizations",
        "source_authorization_versions",
        "source_operational_states",
        "source_discovery_cursors",
        "jobicy_listing_statuses",
        "jobicy_listing_status_history",
        "himalayas_listing_statuses",
        "himalayas_listing_status_history",
        "source_field_assessments",
        "extracted_assertions",
        "source_evidence",
        "extracted_assertion_evidence",
        "official_opportunity_page_reviews",
        "canonical_opportunities",
        "canonical_opportunity_versions",
        "canonical_opportunity_source_links",
        "match_candidates",
        "opportunity_match_decisions",
        "opportunity_match_evaluations",
        "opportunity_match_resolution_cases",
        "opportunity_match_resolution_case_revisions",
        "match_resolution_evidence_changes",
        "match_resolution_acquisition_attempts",
        "cannot_link_constraints",
        "cannot_link_constraint_revisions",
        "opportunity_page_verifications",
        "opportunity_page_review_decisions",
        "opportunity_validation_assessments",
        "opportunity_validation_profiles",
        "opportunity_validation_profile_revisions",
        "source_item_validation_assessments",
        "source_item_deduplication_decisions",
        "job_runs",
        "job_execution_events",
        "process_heartbeats",
    }
    assert set(Base.metadata.tables) == expected

    ddl = {
        table.name: str(__import__("sqlalchemy").schema.CreateTable(table).compile(dialect=dialect))
        for table in Base.metadata.sorted_tables
    }
    assert "TIMESTAMP WITH TIME ZONE" in ddl["source_item_versions"]
    assert "DATE" in ddl["source_item_versions"]
    assert "JSONB" in ddl["source_item_versions"]
    assert "classification JSONB" in ddl["canonical_opportunity_versions"]
    assert "application_deadline DATE" in ddl["canonical_opportunity_versions"]
    assert "application_url TEXT" in ddl["canonical_opportunity_versions"]
    assert "FOREIGN KEY(source_id)" in ddl["source_discovery_cursors"]
    assert "PRIMARY KEY (source_id, query_fingerprint)" in ddl["source_discovery_cursors"]
    assert "CHECK (next_start_record_num >= 0)" in ddl["source_discovery_cursors"]
    source_pointer = next(
        constraint
        for constraint in Base.metadata.tables["source_items"].constraints
        if constraint.name == "fk_source_items_current_version"
    )
    opportunity_pointer = next(
        constraint
        for constraint in Base.metadata.tables["canonical_opportunities"].constraints
        if constraint.name == "fk_canonical_opportunities_current_version"
    )
    assert source_pointer.deferrable is True
    assert "ALTER TABLE source_items ADD CONSTRAINT" in str(
        AddConstraint(source_pointer).compile(dialect=dialect)
    )
    assert opportunity_pointer.deferrable is True
    assert "ALTER TABLE canonical_opportunities ADD CONSTRAINT" in str(
        AddConstraint(opportunity_pointer).compile(dialect=dialect)
    )
    assert (
        "FOREIGN KEY(source_item_id, source_item_version)"
        in (ddl["canonical_opportunity_source_links"])
    )
    assert (
        "FOREIGN KEY(source_item_id, source_item_version)"
        in ddl["source_item_deduplication_decisions"]
    )
    assert "FOREIGN KEY(validation_assessment_id)" in ddl["source_item_deduplication_decisions"]
    assert (
        "FOREIGN KEY(selected_opportunity_id, selected_opportunity_version)"
        in ddl["source_item_deduplication_decisions"]
    )
    assert "UNIQUE (evaluation_key)" in ddl["source_item_deduplication_decisions"]


def test_source_item_snapshot_round_trip_preserves_identity_and_provenance() -> None:
    item = make_source_item()
    parent, version = source_models(item)

    restored = source_item_from_models(parent, version)

    assert restored == item
    assert type(restored.published_at) is date
    assert type(restored.source_updated_at) is datetime
    assert restored.provenance.connector_id == "rss-connector"
    assert restored.provenance.query_id == item.provenance.query_id
    assert restored.completeness == item.completeness


@pytest.mark.parametrize(
    ("calendar_date", "instant", "expected"),
    [
        (date(2026, 12, 1), None, date(2026, 12, 1)),
        (None, NOW, NOW),
        (None, None, None),
    ],
)
def test_source_temporal_mapping_preserves_date_and_instant_types(
    calendar_date,
    instant,
    expected,
) -> None:
    from opportunity_agent.persistence.repositories.catalog import (
        _temporal_columns,
        _temporal_value,
    )

    date_column, instant_column = _temporal_columns(expected)
    assert (date_column, instant_column) == (calendar_date, instant)
    assert _temporal_value(date_column, instant_column, field="published_at") == expected


def test_source_temporal_mapping_rejects_two_simultaneous_precisions() -> None:
    from opportunity_agent.persistence.repositories.catalog import _temporal_value

    with pytest.raises(PersistenceMappingError, match="either a calendar date or an instant"):
        _temporal_value(date(2026, 12, 1), NOW, field="published_at")


def test_completeness_json_round_trip_and_invalid_payloads() -> None:
    assessment = CompletenessAssessment(
        missing_fields=frozenset({"deadline", "funding"}),
        is_truncated=True,
        limitations=("content cut off",),
    )
    assert _completeness_from_json(_completeness_to_json(assessment)) == assessment

    for malformed in (
        None,
        [],
        {"missing_fields": "deadline", "is_truncated": True, "limitations": []},
        {"missing_fields": [], "is_truncated": "yes", "limitations": []},
        {"missing_fields": [], "is_truncated": False, "limitations": [3]},
    ):
        with pytest.raises(PersistenceMappingError):
            _completeness_from_json(malformed)


def test_source_item_mapping_rejects_identity_or_completeness_corruption() -> None:
    item = make_source_item()
    parent, version = source_models(item)

    with pytest.raises(PersistenceMappingError, match="do not match"):
        source_item_from_models(
            SourceItemModel(
                source_item_id=new_entity_id(),
                source_id=parent.source_id,
                external_item_id=parent.external_item_id,
                canonical_url=parent.canonical_url,
                current_version=1,
                created_at=NOW,
            ),
            version,
        )

    version.completeness = {"missing_fields": "not-a-list"}
    with pytest.raises(PersistenceMappingError, match="invalid shape"):
        source_item_from_models(parent, version)


@pytest.mark.asyncio
async def test_source_item_current_read_can_lock_the_stable_identity_row() -> None:
    item = make_source_item()
    parent, version = source_models(item)
    result = SimpleNamespace(one_or_none=Mock(return_value=(parent, version)))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemySourceItemRepository(session)

    restored = await repository.get_current(item.source_item_id, for_update=True)

    assert restored == item
    statement = session.execute.await_args.args[0]
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE OF source_items" in sql


@pytest.mark.asyncio
async def test_source_identity_lookup_locks_both_keys_and_returns_none_when_absent() -> None:
    item = make_source_item()
    lock_result = SimpleNamespace()
    empty_scalars = SimpleNamespace(all=Mock(return_value=[]))
    empty_result = SimpleNamespace(scalars=Mock(return_value=empty_scalars))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[lock_result, lock_result, empty_result])
    )
    repository = SqlAlchemySourceItemRepository(session)

    assert await repository.find_matching_identity(item.identity) is None

    assert session.execute.await_count == 3
    lock_keys = [call.args[1]["lock_key"] for call in session.execute.await_args_list[:2]]
    assert lock_keys == sorted(lock_keys)
    prefix = f"source-item-identity:{item.identity.source_id.hex}:"
    assert all(key.startswith(prefix) for key in lock_keys)


@pytest.mark.asyncio
async def test_source_identity_lookup_rejects_ambiguous_publication_matches() -> None:
    item = make_source_item()
    first, _ = source_models(item)
    second = SourceItemModel(
        source_item_id=new_entity_id(),
        source_id=first.source_id,
        external_item_id=None,
        canonical_url=first.canonical_url,
        current_version=1,
        created_at=NOW,
    )
    lock_result = SimpleNamespace()
    scalars = SimpleNamespace(all=Mock(return_value=[first, second]))
    result = SimpleNamespace(scalars=Mock(return_value=scalars))
    session = SimpleNamespace(execute=AsyncMock(side_effect=[lock_result, lock_result, result]))
    repository = SqlAlchemySourceItemRepository(session)

    with pytest.raises(SourceItemIdentityAmbiguity):
        await repository.find_matching_identity(item.identity)


@pytest.mark.asyncio
async def test_source_item_initial_insert_flushes_parent_before_version() -> None:
    item = make_source_item()
    lock_result = SimpleNamespace()
    empty_scalars = SimpleNamespace(all=Mock(return_value=[]))
    empty_result = SimpleNamespace(scalars=Mock(return_value=empty_scalars))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[lock_result, lock_result, empty_result]),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemySourceItemRepository(session)

    await repository.add_initial(item)

    assert session.add.call_count == 2
    parent, version = (call.args[0] for call in session.add.call_args_list)
    assert isinstance(parent, SourceItemModel)
    assert isinstance(version, SourceItemVersionModel)
    assert parent.current_version == 1
    assert version.version == 1
    assert session.flush.await_count == 2


@pytest.mark.asyncio
async def test_source_item_initial_insert_rejects_existing_scoped_identity() -> None:
    item = make_source_item()
    lock_result = SimpleNamespace()
    scalars = SimpleNamespace(all=Mock(return_value=[source_models(item)[0]]))
    result = SimpleNamespace(scalars=Mock(return_value=scalars))
    session = SimpleNamespace(execute=AsyncMock(side_effect=[lock_result, lock_result, result]))
    repository = SqlAlchemySourceItemRepository(session)

    with pytest.raises(SourceItemIdentityConflict):
        await repository.add_initial(item)


@pytest.mark.asyncio
async def test_source_item_revision_locks_and_advances_exact_current_version() -> None:
    original = make_source_item()
    revised = original.revise(
        identity=original.identity,
        provenance=SourceProvenance(
            source_id=original.identity.source_id,
            connector_id="rss-connector",
            original_url=original.provenance.original_url,
            retrieved_at=NOW + timedelta(days=1),
        ),
        content_fingerprint=FINGERPRINT_B,
        title="Updated title",
        snippet=original.snippet,
        normalized_text="Updated content.",
        author_label=original.author_label,
        raw_content_ref=original.raw_content_ref,
        content_type=original.content_type,
        language=original.language,
        published_at=original.published_at,
        source_updated_at=original.source_updated_at,
        completeness=original.completeness,
    )
    parent, _ = source_models(original)
    previous_version = _source_version_to_model(original)
    result = SimpleNamespace(scalar_one_or_none=Mock(return_value=parent))
    previous_result = SimpleNamespace(scalar_one_or_none=Mock(return_value=previous_version))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[result, previous_result]),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemySourceItemRepository(session)

    await repository.add_revision(revised, expected_previous_version=1)

    assert parent.current_version == 2
    inserted = session.add.call_args.args[0]
    assert isinstance(inserted, SourceItemVersionModel)
    assert inserted.version == 2
    assert session.flush.await_count == 2


@pytest.mark.asyncio
async def test_source_item_revision_rejects_stale_version_and_missing_item() -> None:
    original = make_source_item()
    parent, _ = source_models(original)
    stale_result = SimpleNamespace(scalar_one_or_none=Mock(return_value=parent))
    missing_result = SimpleNamespace(scalar_one_or_none=Mock(return_value=None))
    session = SimpleNamespace(execute=AsyncMock(side_effect=[stale_result, missing_result]))
    repository = SqlAlchemySourceItemRepository(session)

    with pytest.raises(PersistenceConcurrencyConflict):
        await repository.add_revision(original, expected_previous_version=0)
    with pytest.raises(PersistenceResourceNotFound):
        await repository.add_revision(original, expected_previous_version=1)


def test_canonical_opportunity_snapshot_round_trip_with_classification() -> None:
    source_ids = {new_entity_id(), new_entity_id()}
    classification = make_classification()
    opportunity = make_opportunity(source_ids, classification=classification)
    aggregate = CanonicalOpportunityModel(
        opportunity_id=opportunity.opportunity_id,
        current_version=opportunity.version.value,
        current_status=opportunity.status.value,
        created_at=opportunity.created_at,
    )
    version = _opportunity_version_to_model(opportunity)

    restored = canonical_opportunity_from_models(
        aggregate,
        version,
        tuple(source_ids),
    )

    assert restored == opportunity
    assert restored.source_item_ids == frozenset(source_ids)
    assert restored.status is OpportunityStatus.CANDIDATE
    assert restored.classification == classification
    assert restored.application_deadline == date(2027, 1, 31)
    assert restored.application_url == "https://apply.example.org/opportunity"


def test_canonical_opportunity_snapshot_rejects_corrupt_pair_or_missing_sources() -> None:
    opportunity = make_opportunity()
    aggregate = CanonicalOpportunityModel(
        opportunity_id=opportunity.opportunity_id,
        current_version=1,
        current_status=opportunity.status.value,
        created_at=opportunity.created_at,
    )
    version = _opportunity_version_to_model(opportunity)

    with pytest.raises(PersistenceMappingError, match="do not match"):
        canonical_opportunity_from_models(
            CanonicalOpportunityModel(
                opportunity_id=new_entity_id(),
                current_version=1,
                current_status=opportunity.status.value,
                created_at=NOW,
            ),
            version,
            tuple(opportunity.source_item_ids),
        )
    with pytest.raises(PersistenceMappingError, match="reconstructed"):
        canonical_opportunity_from_models(aggregate, version, ())


@pytest.mark.asyncio
async def test_canonical_opportunity_initial_insert_requires_persisted_source_items() -> None:
    opportunity = make_opportunity()
    version_result = SimpleNamespace(all=Mock(return_value=[]))
    session = SimpleNamespace(
        add=Mock(),
        add_all=Mock(),
        flush=AsyncMock(),
        execute=AsyncMock(return_value=version_result),
    )
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    with pytest.raises(PersistenceResourceNotFound):
        await repository.add_initial(opportunity)

    session.add.assert_not_called()
    session.add_all.assert_not_called()


@pytest.mark.asyncio
async def test_canonical_opportunity_initial_insert_persists_versioned_source_links() -> None:
    opportunity = make_opportunity()
    source_id = next(iter(opportunity.source_item_ids))
    version_result = SimpleNamespace(all=Mock(return_value=[(source_id, 3)]))
    session = SimpleNamespace(
        add=Mock(),
        add_all=Mock(),
        flush=AsyncMock(),
        execute=AsyncMock(return_value=version_result),
    )
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    await repository.add_initial(opportunity)

    assert session.add.call_count == 2
    aggregate, version = (call.args[0] for call in session.add.call_args_list)
    assert isinstance(aggregate, CanonicalOpportunityModel)
    assert isinstance(version, CanonicalOpportunityVersionModel)
    assert aggregate.current_version == 1
    assert version.version == 1
    session.add_all.assert_called_once()
    links = session.add_all.call_args.args[0]
    assert len(links) == 1
    assert isinstance(links[0], CanonicalOpportunitySourceLinkModel)
    assert links[0].source_item_version == 3
    assert links[0].attached_in_version == 1
    assert session.flush.await_count == 3


@pytest.mark.asyncio
async def test_opportunity_revision_records_source_versions() -> None:
    source_id = new_entity_id()
    opportunity = make_opportunity({source_id})
    revised = opportunity.revise_details(
        title="Updated opportunity title",
        category=opportunity.category,
        organizer=opportunity.organizer,
        description=opportunity.description,
        at=NOW + timedelta(hours=1),
    )
    aggregate = CanonicalOpportunityModel(
        opportunity_id=opportunity.opportunity_id,
        current_version=1,
        current_status=opportunity.status.value,
        created_at=opportunity.created_at,
    )
    lock_result = SimpleNamespace(scalar_one_or_none=Mock(return_value=aggregate))
    links_scalars = SimpleNamespace(all=Mock(return_value=[source_id]))
    links_result = SimpleNamespace(scalars=Mock(return_value=links_scalars))
    source_versions_result = SimpleNamespace(all=Mock(return_value=[(source_id, 4)]))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[lock_result, links_result, source_versions_result]),
        add=Mock(),
        add_all=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    await repository.add_revision(revised, expected_previous_version=1)

    assert aggregate.current_version == 2
    assert aggregate.current_status == revised.status.value
    assert isinstance(session.add.call_args.args[0], CanonicalOpportunityVersionModel)
    links = session.add_all.call_args.args[0]
    assert len(links) == 1
    assert links[0].attached_in_version == 2
    assert links[0].source_item_version == 4
    assert session.flush.await_count == 3


@pytest.mark.asyncio
async def test_canonical_opportunity_revision_rejects_source_removal_and_stale_version() -> None:
    source_id = new_entity_id()
    opportunity = make_opportunity({source_id})
    stale_lock_result = SimpleNamespace(
        scalar_one_or_none=Mock(
            return_value=CanonicalOpportunityModel(
                opportunity_id=opportunity.opportunity_id,
                current_version=2,
                current_status=opportunity.status.value,
                created_at=opportunity.created_at,
            )
        )
    )
    session = SimpleNamespace(execute=AsyncMock(return_value=stale_lock_result))
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    with pytest.raises(PersistenceConcurrencyConflict):
        await repository.add_revision(opportunity, expected_previous_version=1)

    current_lock_result = SimpleNamespace(
        scalar_one_or_none=Mock(
            return_value=CanonicalOpportunityModel(
                opportunity_id=opportunity.opportunity_id,
                current_version=1,
                current_status=opportunity.status.value,
                created_at=opportunity.created_at,
            )
        )
    )
    links_scalars = SimpleNamespace(all=Mock(return_value=[source_id]))
    links_result = SimpleNamespace(scalars=Mock(return_value=links_scalars))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[current_lock_result, links_result]),
        add=Mock(),
        add_all=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemyCanonicalOpportunityRepository(session)
    removed = CanonicalOpportunity(
        opportunity_id=opportunity.opportunity_id,
        title=opportunity.title,
        category=opportunity.category,
        source_item_ids=frozenset({new_entity_id()}),
        created_at=opportunity.created_at,
        updated_at=NOW + timedelta(hours=1),
        version=opportunity.version.next(),
    )

    with pytest.raises(InvariantViolation, match="cannot silently remove"):
        await repository.add_revision(removed, expected_previous_version=1)

    session.add.assert_not_called()
    session.add_all.assert_not_called()


def test_catalog_uow_protocol_exports() -> None:
    from opportunity_agent.application.ports.repositories import (
        CanonicalOpportunityRepository,
        SourceItemRepository,
    )
    from opportunity_agent.application.ports.transactions import CatalogUnitOfWork
    from opportunity_agent.persistence import SqlAlchemyCatalogUnitOfWork

    assert CanonicalOpportunityRepository is not None
    assert SourceItemRepository is not None
    assert CatalogUnitOfWork is not None
    assert SqlAlchemyCatalogUnitOfWork is not None


def test_canonical_opportunity_snapshot_rejects_invalid_classification_payload() -> None:
    opportunity = make_opportunity(classification=make_classification())
    aggregate = CanonicalOpportunityModel(
        opportunity_id=opportunity.opportunity_id,
        current_version=1,
        current_status=opportunity.status.value,
        created_at=opportunity.created_at,
    )
    version = _opportunity_version_to_model(opportunity)
    assert version.classification is not None
    version.classification["student_relevance_score"] = True

    with pytest.raises(PersistenceMappingError, match="typed fields"):
        canonical_opportunity_from_models(aggregate, version, tuple(opportunity.source_item_ids))


@pytest.mark.asyncio
async def test_list_current_opportunities_for_source_item_returns_complete_groups() -> None:
    shared_source_id = new_entity_id()
    companion_source_id = new_entity_id()
    first = make_opportunity({shared_source_id, companion_source_id})
    second = make_opportunity({shared_source_id})

    def aggregate_for(opportunity: CanonicalOpportunity) -> CanonicalOpportunityModel:
        return CanonicalOpportunityModel(
            opportunity_id=opportunity.opportunity_id,
            current_version=opportunity.version.value,
            current_status=opportunity.status.value,
            created_at=opportunity.created_at,
        )

    first_aggregate = aggregate_for(first)
    second_aggregate = aggregate_for(second)
    rows = [
        (first_aggregate, _opportunity_version_to_model(first), shared_source_id),
        (first_aggregate, _opportunity_version_to_model(first), companion_source_id),
        (second_aggregate, _opportunity_version_to_model(second), shared_source_id),
    ]
    result = SimpleNamespace(all=Mock(return_value=rows))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    opportunities = await repository.list_current_for_source_item(shared_source_id)

    assert session.execute.await_count == 1
    assert len(opportunities) == 2
    by_id = {item.opportunity_id: item for item in opportunities}
    assert by_id[first.opportunity_id].source_item_ids == frozenset(
        {shared_source_id, companion_source_id}
    )
    assert by_id[second.opportunity_id].source_item_ids == frozenset({shared_source_id})


@pytest.mark.asyncio
async def test_list_current_opportunities_for_unknown_source_item_returns_empty() -> None:
    result = SimpleNamespace(all=Mock(return_value=[]))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    opportunities = await repository.list_current_for_source_item(new_entity_id())

    assert opportunities == ()
    session.execute.assert_awaited_once()


def test_canonical_classification_snapshot_round_trip_preserves_exact_evidence_references() -> None:
    source_item_id = new_entity_id()
    assertion_id = new_entity_id()
    evidence_id = new_entity_id()
    classification = OpportunityClassification(
        classifier_version="1.0.0",
        opportunity_type="SCHOLARSHIP",
        target_audience="STUDENTS",
        audience_segments=("undergraduate",),
        student_relevance="DIRECT",
        student_relevance_score=90,
        international_individual_eligibility="NOT_STATED",
        international_organization_eligibility="NOT_STATED",
        foreign_components_allowed=None,
        funding_coverage="NOT_SPECIFIED",
        confidence="HIGH",
        evidence=(
            ClassificationEvidence(
                field="title",
                explanation="The title names a scholarship.",
                source_item_id=source_item_id,
                source_item_version=2,
                assertion_ids=(assertion_id,),
                evidence_ids=(evidence_id,),
            ),
        ),
    )
    opportunity = make_opportunity({source_item_id}, classification=classification)
    aggregate = CanonicalOpportunityModel(
        opportunity_id=opportunity.opportunity_id,
        current_version=1,
        current_status=opportunity.status.value,
        created_at=opportunity.created_at,
    )
    version = _opportunity_version_to_model(opportunity)

    restored = canonical_opportunity_from_models(aggregate, version, (source_item_id,))

    assert restored.classification == classification
    reference = restored.classification.evidence[0] if restored.classification else None
    assert reference is not None
    assert reference.source_item_id == source_item_id
    assert reference.source_item_version == 2
    assert reference.assertion_ids == (assertion_id,)
    assert reference.evidence_ids == (evidence_id,)


def test_canonical_classification_snapshot_reads_legacy_explanation_only_evidence() -> None:
    opportunity = make_opportunity(classification=make_classification())
    aggregate = CanonicalOpportunityModel(
        opportunity_id=opportunity.opportunity_id,
        current_version=1,
        current_status=opportunity.status.value,
        created_at=opportunity.created_at,
    )
    version = _opportunity_version_to_model(opportunity)
    assert version.classification is not None
    legacy = dict(version.classification)
    evidence = cast(list[dict[str, object]], legacy["evidence"])
    legacy["evidence"] = [
        {"field": item["field"], "explanation": item["explanation"]} for item in evidence
    ]
    version.classification = legacy

    restored = canonical_opportunity_from_models(
        aggregate, version, tuple(opportunity.source_item_ids)
    )

    assert restored.classification is not None
    assert all(item.source_item_id is None for item in restored.classification.evidence)


@pytest.mark.asyncio
async def test_get_source_item_versions_restores_requested_order_without_n_plus_one() -> None:
    first = make_source_item(version=1)
    second = make_source_item(source_id=first.identity.source_id, version=2)
    rows = [source_models(second), source_models(first)]
    result = SimpleNamespace(all=Mock(return_value=rows))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemySourceItemRepository(session)

    restored = await repository.get_versions(
        ((first.source_item_id, 1), (second.source_item_id, 2), (first.source_item_id, 1))
    )

    assert restored == (first, second)
    session.execute.assert_awaited_once()
    statement = session.execute.await_args.args[0]
    compiled = str(statement.compile(dialect=postgresql.dialect()))
    assert "source_item_versions.source_item_id" in compiled
    assert "source_item_versions.version" in compiled


@pytest.mark.asyncio
async def test_get_source_item_versions_rejects_missing_immutable_reference() -> None:
    result = SimpleNamespace(all=Mock(return_value=[]))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemySourceItemRepository(session)

    with pytest.raises(PersistenceMappingError, match="missing source-item version"):
        await repository.get_versions(((new_entity_id(), 1),))

    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_source_item_versions_skips_database_for_empty_request() -> None:
    session = SimpleNamespace(execute=AsyncMock())
    repository = SqlAlchemySourceItemRepository(session)

    assert await repository.get_versions(()) == ()
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_version_returns_exact_historical_canonical_snapshot() -> None:
    source_item_id = new_entity_id()
    opportunity = make_opportunity({source_item_id})
    aggregate = CanonicalOpportunityModel(
        opportunity_id=opportunity.opportunity_id,
        current_version=2,
        current_status=opportunity.status.value,
        created_at=opportunity.created_at,
    )
    snapshot = _opportunity_version_to_model(opportunity)
    snapshot.version = 1
    row_result = SimpleNamespace(one_or_none=Mock(return_value=(aggregate, snapshot)))
    links_result = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[source_item_id])))
    )
    session = SimpleNamespace(execute=AsyncMock(side_effect=[row_result, links_result]))
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    restored = await repository.get_version(opportunity.opportunity_id, 1)

    assert restored is not None
    assert restored.opportunity_id == opportunity.opportunity_id
    assert restored.version == opportunity.version
    assert restored.source_item_ids == frozenset({source_item_id})
    statement = session.execute.await_args_list[0].args[0]
    compiled = str(statement.compile(dialect=postgresql.dialect()))
    assert "canonical_opportunity_versions.version" in compiled


@pytest.mark.asyncio
async def test_get_linked_source_item_version_reads_current_snapshot_version() -> None:
    opportunity_id = new_entity_id()
    source_item_id = new_entity_id()
    result = SimpleNamespace(scalar_one_or_none=Mock(return_value=7))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    version = await repository.get_linked_source_item_version(opportunity_id, source_item_id)

    assert version == 7
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_linked_source_item_version_returns_none_when_not_in_current_snapshot() -> None:
    result = SimpleNamespace(scalar_one_or_none=Mock(return_value=None))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    version = await repository.get_linked_source_item_version(new_entity_id(), new_entity_id())

    assert version is None
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_list_current_opportunities_for_source_item_query_compiles_correlated_exists() -> (
    None
):
    result = SimpleNamespace(all=Mock(return_value=[]))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    await repository.list_current_for_source_item(new_entity_id())

    statement = session.execute.call_args.args[0]
    compiled = str(statement.compile(dialect=postgresql.dialect()))
    assert "EXISTS" in compiled
    assert "canonical_opportunity_source_links" in compiled
    assert "canonical_opportunities.current_version" in compiled


@pytest.mark.asyncio
async def test_get_linked_source_item_version_reads_exact_historical_snapshot() -> None:
    from sqlalchemy.dialects import postgresql

    opportunity_id = new_entity_id()
    source_item_id = new_entity_id()
    result = SimpleNamespace(scalar_one_or_none=Mock(return_value=4))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    version = await repository.get_linked_source_item_version(
        opportunity_id,
        source_item_id,
        opportunity_version=7,
    )

    assert version == 4
    statement = session.execute.await_args.args[0]
    sql = str(statement.compile(dialect=postgresql.dialect()))
    assert "canonical_opportunity_source_links.attached_in_version" in sql
    assert "canonical_opportunities" not in sql


@pytest.mark.asyncio
async def test_list_current_source_items_across_sources_uses_one_global_page() -> None:
    first_source_id = new_entity_id()
    second_source_id = new_entity_id()
    first_item = make_source_item(source_id=first_source_id, external_item_id="source-a-1")
    second_item = make_source_item(source_id=second_source_id, external_item_id="source-b-1")
    rows = [source_models(first_item), source_models(second_item)]
    result = SimpleNamespace(all=Mock(return_value=rows))
    session = SimpleNamespace(execute=AsyncMock(return_value=result))
    repository = SqlAlchemySourceItemRepository(session)

    items = await repository.list_current_by_sources(
        (first_source_id, second_source_id),
        limit=11,
        offset=7,
        search="fellowship",
    )

    assert items == (first_item, second_item)
    session.execute.assert_awaited_once()
    statement = session.execute.call_args.args[0]
    sql = str(
        statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
    )
    assert "source_items.source_id IN" in sql
    assert "source_item_versions.retrieved_at DESC" in sql
    assert "source_items.source_id ASC" in sql
    assert "source_items.source_item_id ASC" in sql
    assert "ILIKE" in sql
    assert "himalayas_listing_statuses" in sql
    assert "himalayas-remote-jobs-public-api-v1" in sql
    assert "scheduled_expiry" in sql
    assert "now()" in sql


@pytest.mark.asyncio
async def test_list_current_source_items_across_no_sources_does_not_query_database() -> None:
    session = SimpleNamespace(execute=AsyncMock())
    repository = SqlAlchemySourceItemRepository(session)

    items = await repository.list_current_by_sources((), limit=11, offset=0)

    assert items == ()
    session.execute.assert_not_awaited()
