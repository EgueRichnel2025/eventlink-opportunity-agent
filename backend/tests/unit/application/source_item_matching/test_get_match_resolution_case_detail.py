"""Tests for owner-authorized case detail and audit history reads."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Self

import pytest

from opportunity_agent.application.contracts.queries.get_match_resolution_case_detail import (
    GetMatchResolutionCaseDetailQuery,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.errors import SourceGovernancePermissionDenied
from opportunity_agent.application.security import ProjectOwnerSourceGovernanceAuthorizer
from opportunity_agent.application.use_cases.source_item_matching import (
    GetMatchResolutionCaseDetail,
)
from opportunity_agent.domain.assertions import (
    AssertionStatus,
    Evidence,
    EvidenceLocator,
    EvidenceLocatorKind,
    ExtractedAssertion,
    FieldAssertionAssessment,
    SourceFieldAssessment,
)
from opportunity_agent.domain.matching import (
    CandidateRetrievalMethod,
    MatchBasis,
    MatchCandidate,
    MatchCriterion,
    MatchOutcome,
    MatchResolutionAcquisitionAttempt,
    MatchResolutionCaseEventType,
    MatchResolutionCaseStatus,
    MatchResolutionResumeCondition,
    MatchResolutionTriggerReason,
    OpportunityMatchEvaluation,
    OpportunityMatchEvaluationStatus,
    OpportunityMatchResolutionCase,
    OpportunityMatchResolutionCaseRevision,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance

OWNER_ISSUER = "https://identity.example.test"
OWNER_SUBJECT = "project-owner"
NOW = datetime(2026, 12, 27, 1, 0, tzinfo=UTC)


def actor(subject: str = OWNER_SUBJECT) -> AuthenticatedActor:
    return AuthenticatedActor(
        issuer=OWNER_ISSUER,
        subject=subject,
        authenticated_at=datetime.now(UTC),
        authentication_method="unit-test",
    )


def make_case() -> OpportunityMatchResolutionCase:
    candidate = MatchCandidate(
        source_item_id=new_entity_id(),
        source_item_version=2,
        opportunity_id=new_entity_id(),
        opportunity_version=OpportunityVersion(4),
        retrieval_methods=frozenset({CandidateRetrievalMethod.TRIGRAM_SIMILARITY}),
        retrieval_version="detail-candidate-v1",
        retrieved_at=NOW,
        retrieval_score=Decimal("0.84"),
    )
    evaluation = OpportunityMatchEvaluation.create(
        candidate=candidate,
        status=OpportunityMatchEvaluationStatus.UNCERTAIN,
        suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=(
            MatchBasis(
                criterion=MatchCriterion.UNRESOLVED_IDENTITY,
                assertion_ids=(new_entity_id(),),
                explanation="No decisive official identity field is available.",
            ),
        ),
        rationale="Identity evidence is insufficient to decide.",
        compared_source_item_count=2,
        evaluated_at=NOW,
    )
    return OpportunityMatchResolutionCase.open(evaluation, at=NOW + timedelta(seconds=1))


def make_assertion_and_source_item(
    case: OpportunityMatchResolutionCase,
) -> tuple[ExtractedAssertion, SourceItem]:
    candidate = case.current_evaluation.candidate
    source_id = new_entity_id()
    source_url = "https://opportunities.example.test/original/42"
    identity = SourceIdentity(
        source_id=source_id,
        external_item_id="original-opportunity-42",
        canonical_url=source_url,
    )
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id="official-opportunity-feed",
        original_url=source_url,
        retrieved_at=NOW,
    )
    source_item = SourceItem(
        source_item_id=candidate.source_item_id,
        identity=identity,
        provenance=provenance,
        content_fingerprint="a" * 64,
        retrieved_at=NOW,
        version=candidate.source_item_version,
        title="Original opportunity publication",
        snippet="Applications are open.",
        content_type="text/html",
    )
    evidence = Evidence.capture(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        locator=EvidenceLocator(
            kind=EvidenceLocatorKind.TEXT_QUOTE,
            locator="/content/event-id",
            quote="Official event identifier: EVT-42",
        ),
        observed_value="EVT-42",
        at=NOW,
    )
    assertion = ExtractedAssertion(
        assertion_id=case.current_evaluation.basis[0].assertion_ids[0],
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        field_path="event.identifier",
        value="EVT-42",
        status=AssertionStatus.EXPLICIT,
        evidence=(evidence,),
        confidence=Decimal("0.94"),
        analyzer_version="extractor-v2",
        prompt_version="prompt-v3",
        schema_version="assertions-v1",
        extracted_at=NOW,
    )
    return assertion, source_item


def make_revision(
    case: OpportunityMatchResolutionCase,
    *,
    event: MatchResolutionCaseEventType,
    status: MatchResolutionCaseStatus,
    revision: int,
    at: datetime,
) -> OpportunityMatchResolutionCaseRevision:
    return OpportunityMatchResolutionCaseRevision(
        revision_id=new_entity_id(),
        case_id=case.case_id,
        revision=revision,
        event_type=event,
        evaluation_id=case.current_evaluation.evaluation_id,
        status=status,
        trigger_reason=MatchResolutionTriggerReason.IDENTITY_EVIDENCE_UNRESOLVED,
        resume_condition=(
            MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED
            if status is MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE
            else None
        ),
        closure_rationale=None,
        occurred_at=at,
    )


class MemoryCaseRepository:
    def __init__(self, case: OpportunityMatchResolutionCase | None) -> None:
        self.case = case
        self.revisions: tuple[OpportunityMatchResolutionCaseRevision, ...] = ()
        if case is not None:
            self.revisions = (
                make_revision(
                    case,
                    event=MatchResolutionCaseEventType.OPENED,
                    status=MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
                    revision=1,
                    at=case.opened_at,
                ),
            )
        self.get_calls: list[EntityId] = []
        self.list_calls: list[tuple[EntityId, int, int]] = []
        self.count_calls: list[EntityId] = []

    async def get_by_id(self, case_id: EntityId):
        self.get_calls.append(case_id)
        return self.case if self.case is not None and self.case.case_id == case_id else None

    async def list_revisions(self, case_id: EntityId, *, limit: int, offset: int = 0):
        self.list_calls.append((case_id, limit, offset))
        return self.revisions[offset : offset + limit]

    async def count_revisions(self, case_id: EntityId) -> int:
        self.count_calls.append(case_id)
        return len(self.revisions)


class MemoryEvaluationRepository:
    def __init__(self, evaluations: tuple[OpportunityMatchEvaluation, ...]) -> None:
        self.evaluations = {item.evaluation_id: item for item in evaluations}
        self.calls: list[tuple[EntityId, ...]] = []

    async def get_many_by_ids(self, evaluation_ids: tuple[EntityId, ...]):
        self.calls.append(evaluation_ids)
        return tuple(self.evaluations[identifier] for identifier in evaluation_ids)


class MemorySourceAssertionRepository:
    def __init__(self, assertions: tuple[ExtractedAssertion, ...]) -> None:
        self.assertions = {item.assertion_id: item for item in assertions}
        self.calls: list[tuple[EntityId, ...]] = []
        self.field_assessment_calls: list[tuple[EntityId, ...]] = []
        self.field_assessments: list[SourceFieldAssessment] = []
        for assertion in assertions:
            self.field_assessments.append(
                SourceFieldAssessment(
                    source_item_id=assertion.source_item_id,
                    source_item_version=assertion.source_item_version,
                    analyzer_version=assertion.analyzer_version,
                    prompt_version=assertion.prompt_version,
                    schema_version=assertion.schema_version,
                    assessed_at=assertion.extracted_at,
                    assessment=FieldAssertionAssessment(
                        field_path=assertion.field_path,
                        status=assertion.status,
                        assertions=(assertion,),
                    ),
                )
            )
            self.field_assessments.append(
                SourceFieldAssessment(
                    source_item_id=assertion.source_item_id,
                    source_item_version=assertion.source_item_version,
                    analyzer_version=assertion.analyzer_version,
                    prompt_version=assertion.prompt_version,
                    schema_version=assertion.schema_version,
                    assessed_at=assertion.extracted_at,
                    assessment=FieldAssertionAssessment(
                        field_path="opportunity.deadline",
                        status=AssertionStatus.MISSING,
                        reason="The source publication does not state a deadline.",
                    ),
                )
            )

    async def list_assertions_by_ids(self, assertion_ids: tuple[EntityId, ...]):
        self.calls.append(assertion_ids)
        return tuple(self.assertions[identifier] for identifier in assertion_ids)

    async def list_field_assessments_by_assertion_ids(self, assertion_ids):
        self.field_assessment_calls.append(assertion_ids)
        batch_keys = {
            (
                assertion.source_item_id,
                assertion.source_item_version,
                assertion.analyzer_version,
                assertion.prompt_version,
                assertion.schema_version,
            )
            for assertion in (self.assertions[identifier] for identifier in assertion_ids)
        }
        return tuple(
            item
            for item in self.field_assessments
            if (
                item.source_item_id,
                item.source_item_version,
                item.analyzer_version,
                item.prompt_version,
                item.schema_version,
            )
            in batch_keys
        )


class MemorySourceItemRepository:
    def __init__(self, items: tuple[SourceItem, ...]) -> None:
        self.items = {(item.source_item_id, item.version): item for item in items}
        self.calls: list[tuple[tuple[EntityId, int], ...]] = []

    async def get_versions(self, references: tuple[tuple[EntityId, int], ...]):
        self.calls.append(references)
        return tuple(self.items[reference] for reference in dict.fromkeys(references))


class MemoryAcquisitionRepository:
    def __init__(self, attempts: tuple[MatchResolutionAcquisitionAttempt, ...]) -> None:
        self.attempts = attempts
        self.list_calls: list[tuple[EntityId, int, int]] = []
        self.count_calls: list[EntityId] = []

    async def list_for_case(self, case_id: EntityId, *, limit: int = 100, offset: int = 0):
        self.list_calls.append((case_id, limit, offset))
        return tuple(
            attempt
            for attempt in self.attempts[offset : offset + limit]
            if attempt.case_id == case_id
        )

    async def count_for_case(self, case_id: EntityId) -> int:
        self.count_calls.append(case_id)
        return sum(attempt.case_id == case_id for attempt in self.attempts)


class MemoryUnitOfWork:
    def __init__(self, case: OpportunityMatchResolutionCase | None) -> None:
        self.match_resolution_cases = MemoryCaseRepository(case)
        self.match_evaluations = MemoryEvaluationRepository(
            (case.current_evaluation,) if case is not None else ()
        )
        if case is not None:
            assertion, source_item = make_assertion_and_source_item(case)
            self.source_assertions = MemorySourceAssertionRepository((assertion,))
            self.source_items = MemorySourceItemRepository((source_item,))
        else:
            self.source_assertions = MemorySourceAssertionRepository(())
            self.source_items = MemorySourceItemRepository(())
        attempt = (
            MatchResolutionAcquisitionAttempt.start(
                case_id=case.case_id,
                case_revision=case.revision,
                source_id=new_entity_id(),
                connector_id="synthetic-evidence-search",
                attempt_number=1,
                keyword_fingerprint="a" * 64,
                at=NOW + timedelta(seconds=2),
            )
            if case is not None
            else None
        )
        self.match_resolution_acquisition_attempts = MemoryAcquisitionRepository(
            (attempt,) if attempt is not None else ()
        )
        self.entered = False

    async def __aenter__(self) -> Self:
        self.entered = True
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        return None


def service(
    unit_of_work: MemoryUnitOfWork,
) -> GetMatchResolutionCaseDetail:
    return GetMatchResolutionCaseDetail(
        unit_of_work,
        ProjectOwnerSourceGovernanceAuthorizer(OWNER_ISSUER, OWNER_SUBJECT),
    )


@pytest.mark.asyncio
async def test_owner_can_read_case_detail_with_revisions_and_acquisition_attempts() -> None:
    case = make_case()
    unit_of_work = MemoryUnitOfWork(case)

    result = await service(unit_of_work).execute(
        GetMatchResolutionCaseDetailQuery(case_id=case.case_id, history_limit=10),
        actor=actor(),
    )

    assert result.case == case
    assert len(result.revisions) == 1
    assert result.revisions[0].event_type is MatchResolutionCaseEventType.OPENED
    assert len(result.acquisition_attempts) == 1
    assert result.acquisition_attempts[0].case_id == case.case_id
    assert result.total_revision_count == 1
    assert result.revision_evaluations == (case.current_evaluation,)
    assert len(result.current_assertions) == 1
    traced = result.current_assertions[0]
    assert traced.assertion.field_path == "event.identifier"
    assert traced.assertion.confidence == Decimal("0.94")
    assert traced.assertion.evidence[0].locator.quote == "Official event identifier: EVT-42"
    assert traced.source_item.title == "Original opportunity publication"
    assert traced.source_item.provenance.original_url == (
        "https://opportunities.example.test/original/42"
    )
    assert result.revision_assertions == ((traced,),)
    assert [
        item.field_assessment.assessment.status for item in result.current_field_assessments
    ] == [AssertionStatus.EXPLICIT, AssertionStatus.MISSING]
    missing_assessment = result.current_field_assessments[1].field_assessment.assessment
    assert missing_assessment.reason == "The source publication does not state a deadline."
    assert result.revision_field_assessments == (result.current_field_assessments,)
    assert unit_of_work.source_assertions.field_assessment_calls == [
        tuple(
            dict.fromkeys(
                identifier
                for basis in case.current_evaluation.basis
                for identifier in basis.assertion_ids
            )
        )
    ]
    assert unit_of_work.source_assertions.calls == [
        tuple(
            dict.fromkeys(
                identifier
                for basis in case.current_evaluation.basis
                for identifier in basis.assertion_ids
            )
        )
    ]
    assert unit_of_work.source_items.calls == [
        ((traced.assertion.source_item_id, traced.assertion.source_item_version),)
    ]
    assert result.total_acquisition_attempt_count == 1
    assert result.attempt_limit == 100
    assert result.attempt_offset == 0
    assert unit_of_work.match_resolution_cases.get_calls == [case.case_id]
    assert unit_of_work.match_resolution_cases.list_calls == [(case.case_id, 10, 0)]
    assert unit_of_work.match_resolution_cases.count_calls == [case.case_id]
    assert unit_of_work.match_resolution_acquisition_attempts.list_calls == [(case.case_id, 100, 0)]
    assert unit_of_work.match_resolution_acquisition_attempts.count_calls == [case.case_id]


@pytest.mark.asyncio
async def test_missing_case_returns_empty_detail_without_querying_audit_tables() -> None:
    unit_of_work = MemoryUnitOfWork(None)
    case_id = new_entity_id()

    result = await service(unit_of_work).execute(
        GetMatchResolutionCaseDetailQuery(case_id=case_id),
        actor=actor(),
    )

    assert result.case is None
    assert result.revisions == ()
    assert result.acquisition_attempts == ()
    assert result.total_revision_count == 0
    assert result.revision_evaluations == ()
    assert result.current_assertions == ()
    assert result.revision_assertions == ()
    assert result.current_field_assessments == ()
    assert result.revision_field_assessments == ()
    assert result.total_acquisition_attempt_count == 0
    assert unit_of_work.match_resolution_cases.get_calls == [case_id]
    assert unit_of_work.match_resolution_cases.list_calls == []
    assert unit_of_work.match_resolution_acquisition_attempts.list_calls == []
    assert unit_of_work.match_resolution_acquisition_attempts.count_calls == []


@pytest.mark.asyncio
async def test_non_owner_is_rejected_before_opening_transaction() -> None:
    unit_of_work = MemoryUnitOfWork(make_case())

    with pytest.raises(SourceGovernancePermissionDenied) as error:
        await service(unit_of_work).execute(
            GetMatchResolutionCaseDetailQuery(case_id=new_entity_id()),
            actor=actor("ordinary-user"),
        )

    assert error.value.reason == "ACTOR_IS_NOT_PROJECT_OWNER"
    assert unit_of_work.entered is False


@pytest.mark.asyncio
async def test_detail_reader_forwards_history_offset_without_truncating_total() -> None:
    case = make_case()
    unit_of_work = MemoryUnitOfWork(case)

    result = await service(unit_of_work).execute(
        GetMatchResolutionCaseDetailQuery(
            case_id=case.case_id,
            history_limit=10,
            history_offset=1,
        ),
        actor=actor(),
    )

    assert result.case == case
    assert result.revisions == ()
    assert result.total_revision_count == 1
    assert result.history_offset == 1
    assert unit_of_work.match_resolution_cases.list_calls == [(case.case_id, 10, 1)]


@pytest.mark.asyncio
async def test_detail_reader_paginates_acquisition_attempts_independently() -> None:
    case = make_case()
    unit_of_work = MemoryUnitOfWork(case)

    result = await service(unit_of_work).execute(
        GetMatchResolutionCaseDetailQuery(
            case_id=case.case_id,
            attempt_limit=1,
            attempt_offset=1,
        ),
        actor=actor(),
    )

    assert result.acquisition_attempts == ()
    assert result.total_acquisition_attempt_count == 1
    assert result.attempt_limit == 1
    assert result.attempt_offset == 1
    assert unit_of_work.match_resolution_acquisition_attempts.list_calls == [(case.case_id, 1, 1)]
    assert unit_of_work.match_resolution_acquisition_attempts.count_calls == [case.case_id]


@pytest.mark.asyncio
async def test_detail_reader_preserves_distinct_evaluation_snapshot_for_each_revision() -> None:
    original_case = make_case()
    original_evaluation = original_case.current_evaluation
    historical_evaluation = replace(
        original_evaluation,
        evaluation_id=new_entity_id(),
        evaluated_at=NOW + timedelta(seconds=5),
        rationale="Historical evaluation after the first evidence refresh.",
    )
    current_case = original_case.refresh(
        historical_evaluation,
        at=NOW + timedelta(seconds=6),
    )
    unit_of_work = MemoryUnitOfWork(current_case)
    unit_of_work.match_resolution_cases.revisions = (
        make_revision(
            original_case,
            event=MatchResolutionCaseEventType.OPENED,
            status=MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
            revision=1,
            at=original_case.opened_at,
        ),
        make_revision(
            current_case,
            event=MatchResolutionCaseEventType.EVIDENCE_REFRESHED,
            status=MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
            revision=2,
            at=current_case.updated_at,
        ),
    )
    unit_of_work.match_resolution_cases.list_calls.clear()
    unit_of_work.match_resolution_cases.case = current_case
    unit_of_work.match_evaluations = MemoryEvaluationRepository(
        (original_evaluation, historical_evaluation)
    )

    result = await service(unit_of_work).execute(
        GetMatchResolutionCaseDetailQuery(case_id=current_case.case_id),
        actor=actor(),
    )

    assert result.case == current_case
    assert tuple(item.revision for item in result.revisions) == (1, 2)
    assert tuple(item.evaluation_id for item in result.revisions) == (
        original_evaluation.evaluation_id,
        historical_evaluation.evaluation_id,
    )
    assert result.revision_evaluations == (original_evaluation, historical_evaluation)
    assert result.revision_evaluations[0].rationale != result.case.current_evaluation.rationale
    assert len(result.revision_assertions) == 2
    assert result.revision_assertions[0] == result.revision_assertions[1]
    assert unit_of_work.match_evaluations.calls == [
        (original_evaluation.evaluation_id, historical_evaluation.evaluation_id)
    ]
