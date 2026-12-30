"""Unit tests for atomic evidence-change outbox insertion during assertion persistence."""

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from opportunity_agent.domain.assertions import AssertionStatus, FieldAssertionAssessment
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.persistence.errors import PersistenceMappingError
from opportunity_agent.persistence.models.assertions import (
    ExtractedAssertionEvidenceModel,
    ExtractedAssertionModel,
    SourceEvidenceModel,
    SourceFieldAssessmentModel,
)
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


def _assertion_rows():
    source_item_id = new_entity_id()
    first_id = new_entity_id()
    second_id = new_entity_id()
    first_evidence_id = new_entity_id()
    second_evidence_id = new_entity_id()
    first = ExtractedAssertionModel(
        assertion_id=first_id,
        source_item_id=source_item_id,
        source_item_version=3,
        analyzer_version="extractor-v2",
        prompt_version="prompt-v1",
        schema_version="schema-v3",
        field_path="event.identifier",
        value_type="str",
        value_json="EVT-42",
        status="explicit",
        confidence=Decimal("0.875"),
        inference_rule=None,
        extracted_at=NOW,
    )
    second = ExtractedAssertionModel(
        assertion_id=second_id,
        source_item_id=source_item_id,
        source_item_version=3,
        analyzer_version="extractor-v2",
        prompt_version="prompt-v1",
        schema_version="schema-v3",
        field_path="event.title",
        value_type="str",
        value_json="Research Fellowship",
        status="explicit",
        confidence=Decimal("0.95"),
        inference_rule=None,
        extracted_at=NOW,
    )
    evidence = SourceEvidenceModel(
        evidence_id=first_evidence_id,
        source_item_id=source_item_id,
        source_item_version=3,
        locator_kind="text_quote",
        locator="/content/event-id",
        quote="Official event identifier: EVT-42",
        observed_value="EVT-42",
        captured_at=NOW,
    )
    second_evidence = SourceEvidenceModel(
        evidence_id=second_evidence_id,
        source_item_id=source_item_id,
        source_item_version=3,
        locator_kind="structured_field",
        locator="/content/title",
        quote=None,
        observed_value="Research Fellowship",
        captured_at=NOW,
    )
    link = ExtractedAssertionEvidenceModel(
        assertion_id=first_id,
        evidence_id=first_evidence_id,
        source_item_id=source_item_id,
        source_item_version=3,
    )
    second_link = ExtractedAssertionEvidenceModel(
        assertion_id=second_id,
        evidence_id=second_evidence_id,
        source_item_id=source_item_id,
        source_item_version=3,
    )
    return source_item_id, first, second, (link, second_link), (evidence, second_evidence)


@pytest.mark.asyncio
async def test_list_assertions_by_ids_restores_order_and_attaches_exact_evidence() -> None:
    source_item_id, first, second, links, evidence_rows_data = _assertion_rows()
    assertion_rows = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[first, second])))
    )
    evidence_rows = SimpleNamespace(
        all=Mock(return_value=list(zip(links, evidence_rows_data, strict=True)))
    )
    session = SimpleNamespace(execute=AsyncMock(side_effect=[assertion_rows, evidence_rows]))
    repository = SqlAlchemySourceAssertionRepository(session)

    restored = await repository.list_assertions_by_ids(
        (second.assertion_id, first.assertion_id, second.assertion_id)
    )

    assert tuple(item.assertion_id for item in restored) == (
        second.assertion_id,
        first.assertion_id,
    )
    assert restored[0].field_path == "event.title"
    assert restored[0].evidence[0].observed_value == "Research Fellowship"
    assert restored[1].source_item_id == source_item_id
    assert restored[1].source_item_version == 3
    assert restored[1].confidence == Decimal("0.875")
    assert restored[1].evidence[0].evidence_id == evidence_rows_data[0].evidence_id
    assert restored[1].evidence[0].locator.locator == "/content/event-id"
    assert restored[1].evidence[0].locator.quote == "Official event identifier: EVT-42"
    assert restored[1].evidence[0].observed_value == "EVT-42"
    assert session.execute.await_count == 2


@pytest.mark.asyncio
async def test_list_field_assessments_restores_batch_and_missing_fields() -> None:
    source_item_id, first, second, links, evidence_rows_data = _assertion_rows()
    assessments = [
        SourceFieldAssessmentModel(
            source_item_id=source_item_id,
            source_item_version=3,
            analyzer_version="extractor-v2",
            prompt_version="prompt-v1",
            schema_version="schema-v3",
            field_path="event.identifier",
            status="explicit",
            reason=None,
            assessed_at=NOW,
        ),
        SourceFieldAssessmentModel(
            source_item_id=source_item_id,
            source_item_version=3,
            analyzer_version="extractor-v2",
            prompt_version="prompt-v1",
            schema_version="schema-v3",
            field_path="event.title",
            status="explicit",
            reason=None,
            assessed_at=NOW,
        ),
        SourceFieldAssessmentModel(
            source_item_id=source_item_id,
            source_item_version=3,
            analyzer_version="extractor-v2",
            prompt_version="prompt-v1",
            schema_version="schema-v3",
            field_path="opportunity.deadline",
            status="missing",
            reason="provider_did_not_publish_deadline",
            assessed_at=NOW,
        ),
    ]
    referenced_rows = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[second, first])))
    )
    assessment_rows = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=assessments)))
    )
    batch_assertion_rows = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[first, second])))
    )
    evidence_rows = SimpleNamespace(
        all=Mock(return_value=list(zip(links, evidence_rows_data, strict=True)))
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                referenced_rows,
                assessment_rows,
                batch_assertion_rows,
                evidence_rows,
            ]
        )
    )
    repository = SqlAlchemySourceAssertionRepository(session)

    restored = await repository.list_field_assessments_by_assertion_ids(
        (second.assertion_id, first.assertion_id, second.assertion_id)
    )

    assert [item.assessment.field_path for item in restored] == [
        "event.identifier",
        "event.title",
        "opportunity.deadline",
    ]
    assert restored[0].source_item_id == source_item_id
    assert restored[0].source_item_version == 3
    assert restored[0].analyzer_version == "extractor-v2"
    assert restored[0].assessed_at == NOW
    assert restored[0].assessment.assertions[0].assertion_id == first.assertion_id
    assert restored[1].assessment.assertions[0].assertion_id == second.assertion_id
    missing = restored[2].assessment
    assert missing.status is AssertionStatus.MISSING
    assert missing.reason == "provider_did_not_publish_deadline"
    assert missing.assertions == ()
    assert session.execute.await_count == 4


@pytest.mark.asyncio
async def test_list_field_assessments_preserves_both_conflicting_assertions() -> None:
    source_item_id, referenced, _, _, _ = _assertion_rows()
    conflict_a_id = new_entity_id()
    conflict_b_id = new_entity_id()
    evidence_a_id = new_entity_id()
    evidence_b_id = new_entity_id()
    conflict_a = ExtractedAssertionModel(
        assertion_id=conflict_a_id,
        source_item_id=source_item_id,
        source_item_version=3,
        analyzer_version="extractor-v2",
        prompt_version="prompt-v1",
        schema_version="schema-v3",
        field_path="organizer.name",
        value_type="str",
        value_json="Agency Alpha",
        status="explicit",
        confidence=Decimal("0.91"),
        inference_rule=None,
        extracted_at=NOW,
    )
    conflict_b = ExtractedAssertionModel(
        assertion_id=conflict_b_id,
        source_item_id=source_item_id,
        source_item_version=3,
        analyzer_version="extractor-v2",
        prompt_version="prompt-v1",
        schema_version="schema-v3",
        field_path="organizer.name",
        value_type="str",
        value_json="Agency Beta",
        status="explicit",
        confidence=Decimal("0.89"),
        inference_rule=None,
        extracted_at=NOW,
    )
    field = SourceFieldAssessmentModel(
        source_item_id=source_item_id,
        source_item_version=3,
        analyzer_version="extractor-v2",
        prompt_version="prompt-v1",
        schema_version="schema-v3",
        field_path="organizer.name",
        status="conflicting",
        reason="two_provider_values_disagree",
        assessed_at=NOW,
    )
    evidence_a = SourceEvidenceModel(
        evidence_id=evidence_a_id,
        source_item_id=source_item_id,
        source_item_version=3,
        locator_kind="structured_field",
        locator="organizer.name",
        quote=None,
        observed_value="Agency Alpha",
        captured_at=NOW,
    )
    evidence_b = SourceEvidenceModel(
        evidence_id=evidence_b_id,
        source_item_id=source_item_id,
        source_item_version=3,
        locator_kind="structured_field",
        locator="organizer.name",
        quote=None,
        observed_value="Agency Beta",
        captured_at=NOW,
    )
    links = (
        ExtractedAssertionEvidenceModel(
            assertion_id=conflict_a_id,
            evidence_id=evidence_a_id,
            source_item_id=source_item_id,
            source_item_version=3,
        ),
        ExtractedAssertionEvidenceModel(
            assertion_id=conflict_b_id,
            evidence_id=evidence_b_id,
            source_item_id=source_item_id,
            source_item_version=3,
        ),
    )
    referenced_rows = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[referenced])))
    )
    assessment_rows = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[field])))
    )
    batch_assertion_rows = SimpleNamespace(
        scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[conflict_a, conflict_b])))
    )
    evidence_rows = SimpleNamespace(
        all=Mock(return_value=list(zip(links, (evidence_a, evidence_b), strict=True)))
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[referenced_rows, assessment_rows, batch_assertion_rows, evidence_rows]
        )
    )
    repository = SqlAlchemySourceAssertionRepository(session)

    restored = await repository.list_field_assessments_by_assertion_ids((referenced.assertion_id,))

    assert len(restored) == 1
    conflict = restored[0].assessment
    assert conflict.status is AssertionStatus.CONFLICTING
    assert conflict.reason == "two_provider_values_disagree"
    assert {assertion.value for assertion in conflict.assertions} == {
        "Agency Alpha",
        "Agency Beta",
    }
    assert {assertion.evidence[0].observed_value for assertion in conflict.assertions} == {
        "Agency Alpha",
        "Agency Beta",
    }
    assert session.execute.await_count == 4


@pytest.mark.asyncio
async def test_list_field_assessments_by_assertion_ids_returns_empty_without_database_access() -> (
    None
):
    session = SimpleNamespace(execute=AsyncMock())
    repository = SqlAlchemySourceAssertionRepository(session)

    assert await repository.list_field_assessments_by_assertion_ids(()) == ()
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_field_assessments_by_assertion_ids_fails_closed_for_missing_reference() -> None:
    missing_id = new_entity_id()
    rows = SimpleNamespace(scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[]))))
    session = SimpleNamespace(execute=AsyncMock(return_value=rows))
    repository = SqlAlchemySourceAssertionRepository(session)

    with pytest.raises(
        PersistenceMappingError, match="field assessment references an extracted assertion"
    ):
        await repository.list_field_assessments_by_assertion_ids((missing_id,))

    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_list_assertions_by_ids_returns_empty_without_database_access() -> None:
    session = SimpleNamespace(execute=AsyncMock())
    repository = SqlAlchemySourceAssertionRepository(session)

    assert await repository.list_assertions_by_ids(()) == ()
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_assertions_by_ids_fails_closed_for_missing_reference() -> None:
    missing_id = new_entity_id()
    rows = SimpleNamespace(scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=[]))))
    session = SimpleNamespace(execute=AsyncMock(return_value=rows))
    repository = SqlAlchemySourceAssertionRepository(session)

    with pytest.raises(PersistenceMappingError, match="referenced extracted assertion is missing"):
        await repository.list_assertions_by_ids((missing_id,))

    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_list_source_field_assessments_restores_exact_batch_and_each_assessed_at() -> None:
    source_item_id, *_ = _assertion_rows()
    later = datetime(2026, 12, 26, 9, 30, tzinfo=UTC)
    metadata = [
        SourceFieldAssessmentModel(
            source_item_id=source_item_id,
            source_item_version=3,
            analyzer_version="extractor-v2",
            prompt_version="prompt-v1",
            schema_version="schema-v3",
            field_path="event.identifier",
            status="explicit",
            reason=None,
            assessed_at=NOW,
        ),
        SourceFieldAssessmentModel(
            source_item_id=source_item_id,
            source_item_version=3,
            analyzer_version="extractor-v2",
            prompt_version="prompt-v1",
            schema_version="schema-v3",
            field_path="event.title",
            status="explicit",
            reason=None,
            assessed_at=later,
        ),
    ]
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(
                scalars=Mock(return_value=SimpleNamespace(all=Mock(return_value=metadata)))
            )
        )
    )
    repository = SqlAlchemySourceAssertionRepository(session)
    repository.list_assessments = AsyncMock(
        return_value=(
            FieldAssertionAssessment(
                field_path="event.identifier",
                status=AssertionStatus.MISSING,
                reason="field_not_published",
            ),
            FieldAssertionAssessment(
                field_path="event.title",
                status=AssertionStatus.MISSING,
                reason="field_not_published",
            ),
        )
    )

    restored = await repository.list_source_field_assessments(
        source_item_id=source_item_id,
        source_item_version=3,
        analyzer_version="extractor-v2",
        prompt_version="prompt-v1",
        schema_version="schema-v3",
    )

    assert tuple(item.assessment.field_path for item in restored) == (
        "event.identifier",
        "event.title",
    )
    assert all(item.source_item_id == source_item_id for item in restored)
    assert all(item.source_item_version == 3 for item in restored)
    assert tuple(item.assessed_at for item in restored) == (NOW, later)
    repository.list_assessments.assert_awaited_once_with(
        source_item_id=source_item_id,
        source_item_version=3,
        analyzer_version="extractor-v2",
        prompt_version="prompt-v1",
        schema_version="schema-v3",
    )
    assert session.execute.await_count == 1
