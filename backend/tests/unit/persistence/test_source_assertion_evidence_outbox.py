"""Unit tests for atomic evidence-change outbox insertion during assertion persistence."""

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from opportunity_agent.domain.assertions import AssertionStatus, FieldAssertionAssessment
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.persistence.models.matching import MatchResolutionEvidenceChangeModel
from opportunity_agent.persistence.repositories.source_assertions import (
    SqlAlchemySourceAssertionRepository,
)

NOW = datetime(2026, 12, 25, 23, 45, tzinfo=UTC)


@pytest.mark.asyncio
async def test_new_assertion_batch_writes_evidence_change_to_same_session_transaction() -> None:
    source_item_id = new_entity_id()
    existing_rows = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[])))
    )
    session = SimpleNamespace(
        execute=AsyncMock(side_effect=[SimpleNamespace(), existing_rows]),
        add_all=Mock(),
        add=Mock(),
        flush=AsyncMock(),
    )
    repository = SqlAlchemySourceAssertionRepository(session)
    assessments = (
        FieldAssertionAssessment(
            field_path="funding.award_floor",
            status=AssertionStatus.MISSING,
            reason="provider_field_not_present",
        ),
    )

    persisted = await repository.add_assessments(
        source_item_id=source_item_id,
        source_item_version=4,
        analyzer_version="extractor-v2",
        prompt_version="prompt-v1",
        schema_version="schema-v3",
        assessed_at=NOW,
        assessments=assessments,
    )

    assert persisted is True
    session.flush.assert_awaited()  # assertions/evidence and notification all flush in this UOW
    outbox_model = session.add.call_args.args[0]
    assert isinstance(outbox_model, MatchResolutionEvidenceChangeModel)
    assert outbox_model.source_item_id == source_item_id
    assert outbox_model.source_item_version == 4
    assert outbox_model.analyzer_version == "extractor-v2"
    assert outbox_model.prompt_version == "prompt-v1"
    assert outbox_model.schema_version == "schema-v3"
    assert outbox_model.occurred_at == NOW
    assert outbox_model.processed_at is None
    assert session.flush.await_count == 4
