"""Service-local identifier creation and types."""

from typing import NewType
from uuid import UUID, uuid7

EntityId = NewType("EntityId", UUID)


def new_entity_id() -> EntityId:
    """Create a UUIDv7 for a new internal entity.

    UUIDs identify records; they are not secrets, authorization tokens, or
    idempotency keys. Idempotency remains an explicit business contract.
    """
    return EntityId(uuid7())
