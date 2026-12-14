"""Additional failure-path and historical-read coverage for catalogue repositories."""

from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from test_catalog_persistence import NOW, make_opportunity, make_source_item, source_models

from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item_observation import (
    SourceItemObservation,
)
from opportunity_agent.persistence.errors import (
    PersistenceMappingError,
    SourceItemIdentityConflict,
)
from opportunity_agent.persistence.models import (
    CanonicalOpportunityModel,
)
from opportunity_agent.persistence.repositories.catalog import (
    SqlAlchemyCanonicalOpportunityRepository,
    SqlAlchemySourceItemRepository,
    _opportunity_version_to_model,
)
from opportunity_agent.persistence.repositories.source_item_observations import (
    SqlAlchemySourceItemObservationRepository,
)
from opportunity_agent.persistence.transactions import SqlAlchemyCatalogUnitOfWork


@pytest.mark.asyncio
async def test_source_identity_lookup_reads_exactly_one_current_publication() -> None:
    source = make_source_item()
    identity_model, version_model = source_models(source)
    lock = SimpleNamespace()
    matches = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[identity_model])))
    )
    current = SimpleNamespace(one_or_none=Mock(return_value=(identity_model, version_model)))
    session = SimpleNamespace(execute=AsyncMock(side_effect=[lock, lock, matches, current]))

    result = await SqlAlchemySourceItemRepository(session).find_matching_identity(source.identity)

    assert result == source


@pytest.mark.asyncio
async def test_source_item_reads_return_none_and_initial_insert_rejects_non_initial_version() -> (
    None
):
    source = make_source_item()
    revised = replace(source, version=2, retrieved_at=NOW + timedelta(days=1))
    missing = SimpleNamespace(one_or_none=Mock(return_value=None))
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[missing, missing]), add=Mock(), flush=AsyncMock()
    )
    repository = SqlAlchemySourceItemRepository(session)

    assert await repository.get_current(source.source_item_id) is None
    assert await repository.get_version(source.source_item_id, 9) is None
    with pytest.raises(InvariantViolation, match="version one"):
        await repository.add_initial(revised)


@pytest.mark.asyncio
async def test_source_item_initial_insert_maps_duplicate_identity_to_conflict() -> None:
    source = make_source_item()
    identity_model, _ = source_models(source)
    lock = SimpleNamespace()
    matches = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[identity_model])))
    )
    session = SimpleNamespace(execute=AsyncMock(side_effect=[lock, lock, matches]))

    with pytest.raises(SourceItemIdentityConflict):
        await SqlAlchemySourceItemRepository(session).add_initial(source)


@pytest.mark.asyncio
async def test_canonical_opportunity_reads_current_and_historical_versions() -> None:
    source_a = new_entity_id()
    source_b = new_entity_id()
    first = make_opportunity({source_a})
    second = first.attach_source_item(source_b, at=NOW + timedelta(hours=1))
    aggregate = CanonicalOpportunityModel(
        opportunity_id=first.opportunity_id,
        current_version=2,
        current_status=second.status.value,
        created_at=first.created_at,
    )
    links_current = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[source_a, source_b])))
    )
    links_old = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[source_a])))
    )
    current_row = SimpleNamespace(
        one_or_none=Mock(return_value=(aggregate, _opportunity_version_to_model(second)))
    )
    old_row = SimpleNamespace(
        one_or_none=Mock(return_value=(aggregate, _opportunity_version_to_model(first)))
    )
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[current_row, links_current, old_row, links_old])
    )
    repository = SqlAlchemyCanonicalOpportunityRepository(session)

    assert await repository.get_current(first.opportunity_id) == second
    assert await repository.get_version(first.opportunity_id, 1) == first


@pytest.mark.asyncio
async def test_canonical_opportunity_reads_report_missing_rows_and_reject_status_mismatch() -> None:
    missing = SimpleNamespace(one_or_none=Mock(return_value=None))
    session = SimpleNamespace(execute=AsyncMock(side_effect=[missing, missing]))
    repository = SqlAlchemyCanonicalOpportunityRepository(session)
    identifier = new_entity_id()
    assert await repository.get_current(identifier) is None
    assert await repository.get_version(identifier, 1) is None

    opportunity = make_opportunity()
    aggregate = CanonicalOpportunityModel(
        opportunity_id=opportunity.opportunity_id,
        current_version=1,
        current_status="REVIEW_REQUIRED",
        created_at=opportunity.created_at,
    )
    with pytest.raises(PersistenceMappingError, match="status does not match"):
        from opportunity_agent.persistence.repositories.catalog import (
            canonical_opportunity_from_models,
        )

        canonical_opportunity_from_models(
            aggregate,
            _opportunity_version_to_model(opportunity),
            tuple(opportunity.source_item_ids),
        )


@pytest.mark.asyncio
async def test_catalog_unit_of_work_properties_remain_unavailable_after_exit() -> None:
    session = SimpleNamespace(
        begin=AsyncMock(), commit=AsyncMock(), rollback=AsyncMock(), close=AsyncMock()
    )
    unit_of_work = SqlAlchemyCatalogUnitOfWork(Mock(return_value=session))
    async with unit_of_work as transaction:
        await transaction.commit()
    with pytest.raises(RuntimeError, match="has not been entered"):
        _ = unit_of_work.source_items
    with pytest.raises(RuntimeError, match="has not been entered"):
        _ = unit_of_work.source_item_observations
    with pytest.raises(RuntimeError, match="has not been entered"):
        _ = unit_of_work.opportunities


@pytest.mark.asyncio
async def test_source_item_observation_repository_appends_exact_version_and_provenance() -> None:
    source = make_source_item()
    observation = SourceItemObservation.create(
        source_item_id=source.source_item_id,
        source_item_version=1,
        provenance=source.provenance,
    )
    session = SimpleNamespace(add=Mock(), flush=AsyncMock())

    await SqlAlchemySourceItemObservationRepository(session).add(observation)

    model = session.add.call_args.args[0]
    assert model.observation_id == observation.observation_id
    assert model.source_item_id == source.source_item_id
    assert model.source_item_version == 1
    assert model.connector_id == source.provenance.connector_id
    assert model.original_url == source.provenance.original_url
    assert model.retrieved_at == source.provenance.retrieved_at
    assert model.query_id == source.provenance.query_id
    assert model.job_id == source.provenance.job_id
    session.flush.assert_awaited_once()
