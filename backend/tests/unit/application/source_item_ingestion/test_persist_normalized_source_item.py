"""Application tests for idempotent normalized source publication persistence."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Self

import pytest

from opportunity_agent.application.contracts.commands import PersistNormalizedSourceItemCommand
from opportunity_agent.application.contracts.results import SourceItemPersistenceDisposition
from opportunity_agent.application.errors import SourceUsageDenied
from opportunity_agent.application.use_cases.source_item_ingestion import (
    PersistNormalizedSourceItem,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    SourceAccessMethod,
    SourceOperation,
)
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.entities.source_item_observation import (
    SourceItemObservation,
)
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance

NOW = datetime(2026, 12, 14, 16, 0, tzinfo=UTC)
SOURCE_ID = new_entity_id()


def make_candidate(
    *,
    fingerprint: str | None = "a" * 64,
    retrieved_at: datetime = NOW,
    title: str = "Opportunity title",
) -> SourceItem:
    identity = SourceIdentity(
        source_id=SOURCE_ID,
        external_item_id="publication-001",
        canonical_url="https://example.org/opportunities/001",
    )
    provenance = SourceProvenance(
        source_id=SOURCE_ID,
        connector_id="application-test-connector",
        original_url="https://example.org/opportunities/001",
        retrieved_at=retrieved_at,
    )
    return SourceItem.create(
        identity=identity,
        provenance=provenance,
        content_fingerprint=fingerprint,
        title=title,
        normalized_text=f"Content for {title}",
        content_type="text/html",
    )


def approved_storage_authorization(
    source_item: SourceItem,
    *,
    operation: SourceOperation = SourceOperation.STORE_CONTENT,
    due_at: datetime | None = NOW + timedelta(days=30),
) -> SourceAuthorization:
    """Build exact, source-scoped permission evidence for test acquisitions."""
    return SourceAuthorization(
        source_id=source_item.identity.source_id,
        source_name="Approved application test source",
        governance_status=GovernanceStatus.APPROVED,
        approved_scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.PUBLIC_FEED,
                        operation=operation,
                        content_type="text/html",
                        purpose="opportunity_discovery",
                    )
                }
            )
        ),
        policy_reference="https://example.org/terms",
        policy_version="test-policy-v1",
        reviewed_at=NOW - timedelta(days=1),
        review_due_at=due_at,
    )


def make_command(
    candidate: SourceItem,
    *,
    authorization: SourceAuthorization | None = None,
    include_authorization: bool = True,
    purpose: str = "opportunity_discovery",
) -> PersistNormalizedSourceItemCommand:
    """Build a persistence request with reviewed storage permission by default."""
    selected_authorization = authorization
    if include_authorization and selected_authorization is None:
        selected_authorization = approved_storage_authorization(candidate)
    return PersistNormalizedSourceItemCommand(
        source_item=candidate,
        source_authorization=selected_authorization,
        access_method=SourceAccessMethod.PUBLIC_FEED,
        purpose=purpose,
    )


class MemorySourceItemRepository:
    """Identity-aware fake that models the version compare-and-swap contract."""

    def __init__(self) -> None:
        self.current: SourceItem | None = None
        self.initial_writes: list[SourceItem] = []
        self.revisions: list[SourceItem] = []

    async def find_matching_identity(self, identity: SourceIdentity) -> SourceItem | None:
        if self.current is not None and self.current.identity.identifies_same_publication(identity):
            return self.current
        return None

    async def add_initial(self, item: SourceItem) -> None:
        if self.current is not None:
            raise InvariantViolation("DUPLICATE_SOURCE_ITEM", "Source item already exists.")
        self.current = item
        self.initial_writes.append(item)

    async def add_revision(
        self,
        item: SourceItem,
        *,
        expected_previous_version: int,
    ) -> None:
        if self.current is None or self.current.version != expected_previous_version:
            raise InvariantViolation("SOURCE_VERSION_CONFLICT", "Source version changed.")
        self.current = item
        self.revisions.append(item)


class MemorySourceItemObservationRepository:
    """Append-only fake for exact-version acquisition observations."""

    def __init__(self) -> None:
        self.observations: list[SourceItemObservation] = []
        self.fail_on_add = False

    async def add(self, observation: SourceItemObservation) -> None:
        if self.fail_on_add:
            raise RuntimeError("observation persistence failed")
        self.observations.append(observation)


class MemoryCatalogUnitOfWork:
    """Transaction fake that restores source and observation writes on rollback."""

    def __init__(self) -> None:
        self.source_items = MemorySourceItemRepository()
        self.source_item_observations = MemorySourceItemObservationRepository()
        self.opportunities = object()
        self.commit_count = 0
        self.rollback_count = 0
        self._committed = False
        self._source_snapshot: SourceItem | None = None
        self._initial_snapshot = 0
        self._revision_snapshot = 0
        self._observation_snapshot = 0

    async def __aenter__(self) -> Self:
        self._committed = False
        self._source_snapshot = self.source_items.current
        self._initial_snapshot = len(self.source_items.initial_writes)
        self._revision_snapshot = len(self.source_items.revisions)
        self._observation_snapshot = len(self.source_item_observations.observations)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if exc_type is not None or not self._committed:
            self.rollback_count += 1
            self.source_items.current = self._source_snapshot
            del self.source_items.initial_writes[self._initial_snapshot :]
            del self.source_items.revisions[self._revision_snapshot :]
            del self.source_item_observations.observations[self._observation_snapshot :]

    async def commit(self) -> None:
        self.commit_count += 1
        self._committed = True


@pytest.mark.asyncio
async def test_new_publication_is_persisted_with_its_first_acquisition_observation() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    result = await PersistNormalizedSourceItem(unit_of_work).execute(make_command(make_candidate()))

    assert result.disposition is SourceItemPersistenceDisposition.CREATED
    assert result.source_item.version == 1
    assert result.observation.source_item_id == result.source_item.source_item_id
    assert result.observation.source_item_version == 1
    assert unit_of_work.source_items.initial_writes == [result.source_item]
    assert unit_of_work.source_item_observations.observations == [result.observation]
    assert unit_of_work.commit_count == 1
    assert unit_of_work.rollback_count == 0


@pytest.mark.asyncio
async def test_repeated_unchanged_publication_adds_observation_without_new_version() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    use_case = PersistNormalizedSourceItem(unit_of_work)
    first = await use_case.execute(make_command(make_candidate()))
    repeated = await use_case.execute(
        make_command(make_candidate(retrieved_at=NOW + timedelta(minutes=30)))
    )

    assert repeated.disposition is SourceItemPersistenceDisposition.UNCHANGED
    assert repeated.source_item.source_item_id == first.source_item.source_item_id
    assert repeated.source_item.version == 1
    assert len(unit_of_work.source_items.initial_writes) == 1
    assert not unit_of_work.source_items.revisions
    observed_versions = [
        item.source_item_version for item in unit_of_work.source_item_observations.observations
    ]
    assert observed_versions == [1, 1]
    assert unit_of_work.commit_count == 2


@pytest.mark.asyncio
async def test_changed_publication_content_appends_version_and_observation_atomically() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    use_case = PersistNormalizedSourceItem(unit_of_work)
    first = await use_case.execute(make_command(make_candidate()))
    updated = await use_case.execute(
        make_command(
            make_candidate(
                fingerprint="b" * 64,
                retrieved_at=NOW + timedelta(hours=1),
                title="Updated opportunity title",
            )
        )
    )

    assert updated.disposition is SourceItemPersistenceDisposition.REVISED
    assert updated.source_item.source_item_id == first.source_item.source_item_id
    assert updated.source_item.version == 2
    assert unit_of_work.source_items.revisions == [updated.source_item]
    observed_versions = [
        item.source_item_version for item in unit_of_work.source_item_observations.observations
    ]
    assert observed_versions == [1, 2]
    assert unit_of_work.commit_count == 2


@pytest.mark.asyncio
async def test_observation_failure_rolls_back_new_source_item_write() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    unit_of_work.source_item_observations.fail_on_add = True

    with pytest.raises(RuntimeError, match="observation persistence failed"):
        await PersistNormalizedSourceItem(unit_of_work).execute(make_command(make_candidate()))

    assert unit_of_work.source_items.current is None
    assert not unit_of_work.source_items.initial_writes
    assert not unit_of_work.source_item_observations.observations
    assert unit_of_work.commit_count == 0
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_non_initial_candidate_version_is_rejected_before_transaction() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    candidate = replace(make_candidate(), version=2)

    with pytest.raises(InvariantViolation, match="version one"):
        await PersistNormalizedSourceItem(unit_of_work).execute(make_command(candidate))

    assert unit_of_work.commit_count == 0
    assert unit_of_work.rollback_count == 0


@pytest.mark.asyncio
async def test_known_publication_without_fingerprint_is_not_guessed_unchanged() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    use_case = PersistNormalizedSourceItem(unit_of_work)
    await use_case.execute(make_command(make_candidate()))

    with pytest.raises(InvariantViolation, match="content fingerprint"):
        await use_case.execute(
            make_command(
                make_candidate(
                    fingerprint=None,
                    retrieved_at=NOW + timedelta(minutes=10),
                )
            )
        )

    assert unit_of_work.source_items.current is not None
    assert unit_of_work.source_items.current.version == 1
    assert len(unit_of_work.source_item_observations.observations) == 1
    assert unit_of_work.commit_count == 1
    assert unit_of_work.rollback_count == 1


@pytest.mark.asyncio
async def test_storage_without_authorization_is_rejected_before_transaction() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()

    with pytest.raises(SourceUsageDenied) as error:
        await PersistNormalizedSourceItem(unit_of_work).execute(
            make_command(make_candidate(), include_authorization=False)
        )

    assert error.value.code == "AUTHORIZATION_MISSING"
    assert unit_of_work.commit_count == 0
    assert unit_of_work.rollback_count == 0
    assert not unit_of_work.source_items.initial_writes


@pytest.mark.asyncio
async def test_storage_requires_an_explicit_store_content_permission() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    candidate = make_candidate()
    authorization = approved_storage_authorization(
        candidate,
        operation=SourceOperation.FETCH_DETAILS,
    )

    with pytest.raises(SourceUsageDenied) as error:
        await PersistNormalizedSourceItem(unit_of_work).execute(
            make_command(candidate, authorization=authorization)
        )

    assert error.value.code == "OPERATION_OUTSIDE_SCOPE"
    assert unit_of_work.commit_count == 0
    assert not unit_of_work.source_items.initial_writes


@pytest.mark.asyncio
async def test_storage_rejects_authorization_for_another_source() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    candidate = make_candidate()
    authorization = replace(
        approved_storage_authorization(candidate),
        source_id=new_entity_id(),
    )

    with pytest.raises(SourceUsageDenied) as error:
        await PersistNormalizedSourceItem(unit_of_work).execute(
            make_command(candidate, authorization=authorization)
        )

    assert error.value.code == "AUTHORIZATION_SOURCE_MISMATCH"
    assert unit_of_work.commit_count == 0


@pytest.mark.asyncio
async def test_storage_rejects_missing_content_type_without_guessing() -> None:
    unit_of_work = MemoryCatalogUnitOfWork()
    candidate = replace(make_candidate(), content_type=None)

    with pytest.raises(SourceUsageDenied) as error:
        await PersistNormalizedSourceItem(unit_of_work).execute(make_command(candidate))

    assert error.value.code == "CONTENT_TYPE_MISSING"
    assert unit_of_work.commit_count == 0
