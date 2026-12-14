"""Tests for internal entity identifiers."""

from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from opportunity_agent.domain.shared.identifiers import new_entity_id


def test_new_entity_id_returns_uuid_version_7() -> None:
    entity_id = new_entity_id()

    assert isinstance(entity_id, UUID)
    assert entity_id.version == 7


def test_new_entity_ids_are_unique_across_concurrent_calls() -> None:
    amount = 2_000

    with ThreadPoolExecutor(max_workers=8) as executor:
        identifiers = list(executor.map(lambda _: new_entity_id(), range(amount)))

    assert len(identifiers) == amount
    assert len(set(identifiers)) == amount
