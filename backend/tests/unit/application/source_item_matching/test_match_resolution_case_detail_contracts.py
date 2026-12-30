"""Validation of the owner case-detail read contracts."""

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from opportunity_agent.application.contracts.queries.get_match_resolution_case_detail import (
    GetMatchResolutionCaseDetailQuery,
)
from opportunity_agent.application.contracts.results.match_resolution_case_detail_results import (
    GetMatchResolutionCaseDetailResult,
    MatchResolutionCaseAssertionDetail,
    MatchResolutionCaseFieldAssessmentDetail,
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
    OpportunityMatchEvaluation,
    OpportunityMatchEvaluationStatus,
    OpportunityMatchResolutionCase,
    OpportunityMatchResolutionCaseRevision,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance

NOW = datetime(2026, 12, 27, 1, 0, tzinfo=UTC)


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
    return OpportunityMatchResolutionCase.open(evaluation, at=NOW)


def make_assertion_detail(
    case: OpportunityMatchResolutionCase,
) -> MatchResolutionCaseAssertionDetail:
    candidate = case.current_evaluation.candidate
    source_id = new_entity_id()
    url = "https://opportunities.example.test/contract/42"
    source_item = SourceItem(
        source_item_id=candidate.source_item_id,
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="contract-42",
            canonical_url=url,
        ),
        provenance=SourceProvenance(
            source_id=source_id,
            connector_id="official-feed",
            original_url=url,
            retrieved_at=NOW,
        ),
        content_fingerprint="b" * 64,
        retrieved_at=NOW,
        version=candidate.source_item_version,
        title="Contract test publication",
    )
    evidence = Evidence.capture(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        locator=EvidenceLocator(
            kind=EvidenceLocatorKind.TEXT_QUOTE,
            locator="/event/identifier",
            quote="Identifier: EVT-42",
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
        confidence=Decimal("0.91"),
        analyzer_version="extractor-v1",
        prompt_version="prompt-v1",
        schema_version="schema-v1",
        extracted_at=NOW,
    )
    return MatchResolutionCaseAssertionDetail(assertion=assertion, source_item=source_item)


def make_field_assessment_details(
    case: OpportunityMatchResolutionCase,
) -> tuple[MatchResolutionCaseFieldAssessmentDetail, ...]:
    assertion_detail = make_assertion_detail(case)
    assertion = assertion_detail.assertion
    common = {
        "source_item_id": assertion.source_item_id,
        "source_item_version": assertion.source_item_version,
        "analyzer_version": assertion.analyzer_version,
        "prompt_version": assertion.prompt_version,
        "schema_version": assertion.schema_version,
        "assessed_at": NOW,
    }
    present = SourceFieldAssessment(
        **common,
        assessment=FieldAssertionAssessment(
            field_path=assertion.field_path,
            status=assertion.status,
            assertions=(assertion,),
        ),
    )
    missing = SourceFieldAssessment(
        **common,
        assessment=FieldAssertionAssessment(
            field_path="opportunity.deadline",
            status=AssertionStatus.MISSING,
            reason="The official publication does not provide a deadline.",
        ),
    )
    return (
        MatchResolutionCaseFieldAssessmentDetail(present, assertion_detail.source_item),
        MatchResolutionCaseFieldAssessmentDetail(missing, assertion_detail.source_item),
    )


def test_case_assertion_detail_rejects_a_different_source_publication_version() -> None:
    detail = make_assertion_detail(make_case())
    changed_source = replace(detail.source_item, version=detail.source_item.version + 1)

    with pytest.raises(ValueError, match="exact referenced source version"):
        MatchResolutionCaseAssertionDetail(
            assertion=detail.assertion,
            source_item=changed_source,
        )


def test_detail_result_rejects_a_missing_current_assertion_trace() -> None:
    case = make_case()

    with pytest.raises(ValueError, match="Current evaluation assertion trace is incomplete"):
        GetMatchResolutionCaseDetailResult(
            case=case,
            revisions=(),
            revision_evaluations=(),
            current_assertions=(),
            revision_assertions=(),
            current_field_assessments=(),
            revision_field_assessments=(),
            acquisition_attempts=(),
            total_revision_count=case.revision,
            history_limit=10,
            history_offset=0,
            total_acquisition_attempt_count=0,
            attempt_limit=10,
            attempt_offset=0,
        )


def test_detail_query_accepts_bounded_history_pages() -> None:
    query = GetMatchResolutionCaseDetailQuery(
        case_id=new_entity_id(),
        history_limit=25,
        history_offset=50,
    )

    assert query.history_limit == 25
    assert query.history_offset == 50
    assert query.attempt_limit == 100
    assert query.attempt_offset == 0


@pytest.mark.parametrize(
    ("limit", "offset", "message"),
    [
        (0, 0, "page size"),
        (101, 0, "page size"),
        (10, -1, "offset"),
        (10, 10_001, "offset"),
    ],
)
def test_detail_query_rejects_invalid_history_pages(
    limit: int,
    offset: int,
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        GetMatchResolutionCaseDetailQuery(
            case_id=new_entity_id(),
            history_limit=limit,
            history_offset=offset,
        )


def test_detail_result_allows_a_missing_case_only_without_history() -> None:
    result = GetMatchResolutionCaseDetailResult(
        case=None,
        revisions=(),
        revision_evaluations=(),
        current_assertions=(),
        revision_assertions=(),
        current_field_assessments=(),
        revision_field_assessments=(),
        acquisition_attempts=(),
        total_revision_count=0,
        history_limit=100,
        history_offset=0,
        total_acquisition_attempt_count=0,
        attempt_limit=100,
        attempt_offset=0,
    )

    assert result.case is None


def test_detail_result_rejects_audit_count_that_disagrees_with_current_case_revision() -> None:
    case = make_case()
    with pytest.raises(ValueError, match="must match its current revision"):
        GetMatchResolutionCaseDetailResult(
            case=case,
            revisions=(),
            revision_evaluations=(),
            current_assertions=(make_assertion_detail(case),),
            revision_assertions=(),
            current_field_assessments=make_field_assessment_details(case),
            revision_field_assessments=(),
            acquisition_attempts=(),
            total_revision_count=0,
            history_limit=100,
            history_offset=0,
            total_acquisition_attempt_count=0,
            attempt_limit=100,
            attempt_offset=0,
        )


@pytest.mark.parametrize(
    ("limit", "offset", "message"),
    [
        (0, 0, "page size"),
        (101, 0, "page size"),
        (10, -1, "offset"),
        (10, 10_001, "offset"),
    ],
)
def test_detail_query_rejects_invalid_acquisition_attempt_pages(
    limit: int,
    offset: int,
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        GetMatchResolutionCaseDetailQuery(
            case_id=new_entity_id(),
            attempt_limit=limit,
            attempt_offset=offset,
        )


def test_detail_result_rejects_acquisition_total_smaller_than_returned_page() -> None:
    case = make_case()
    attempt = MatchResolutionAcquisitionAttempt.start(
        case_id=case.case_id,
        case_revision=case.revision,
        source_id=new_entity_id(),
        connector_id="synthetic-evidence-search",
        attempt_number=1,
        keyword_fingerprint="c" * 64,
        at=NOW,
    )

    with pytest.raises(ValueError, match="acquisition total cannot be smaller than its page"):
        GetMatchResolutionCaseDetailResult(
            case=case,
            revisions=(),
            revision_evaluations=(),
            current_assertions=(make_assertion_detail(case),),
            revision_assertions=(),
            current_field_assessments=make_field_assessment_details(case),
            revision_field_assessments=(),
            acquisition_attempts=(attempt,),
            total_revision_count=1,
            history_limit=100,
            history_offset=0,
            total_acquisition_attempt_count=0,
            attempt_limit=10,
            attempt_offset=0,
        )


def test_detail_result_rejects_attempt_belonging_to_another_case() -> None:
    case = make_case()
    attempt = MatchResolutionAcquisitionAttempt.start(
        case_id=new_entity_id(),
        case_revision=1,
        source_id=new_entity_id(),
        connector_id="synthetic-evidence-search",
        attempt_number=1,
        keyword_fingerprint="d" * 64,
        at=NOW,
    )

    with pytest.raises(ValueError, match="attempt from another case"):
        GetMatchResolutionCaseDetailResult(
            case=case,
            revisions=(),
            revision_evaluations=(),
            current_assertions=(make_assertion_detail(case),),
            revision_assertions=(),
            current_field_assessments=make_field_assessment_details(case),
            revision_field_assessments=(),
            acquisition_attempts=(attempt,),
            total_revision_count=1,
            history_limit=100,
            history_offset=0,
            total_acquisition_attempt_count=1,
            attempt_limit=10,
            attempt_offset=0,
        )


def make_revision(case: OpportunityMatchResolutionCase) -> OpportunityMatchResolutionCaseRevision:
    return OpportunityMatchResolutionCaseRevision(
        revision_id=new_entity_id(),
        case_id=case.case_id,
        revision=1,
        event_type=MatchResolutionCaseEventType.OPENED,
        evaluation_id=case.current_evaluation.evaluation_id,
        status=MatchResolutionCaseStatus.WAITING_FOR_EVIDENCE,
        trigger_reason=case.trigger_reason,
        resume_condition=MatchResolutionResumeCondition.RELEVANT_EVIDENCE_CHANGED,
        closure_rationale=None,
        occurred_at=case.opened_at,
    )


def test_detail_result_requires_one_historical_evaluation_per_revision() -> None:
    case = make_case()
    revision = make_revision(case)

    with pytest.raises(ValueError, match="Every case revision must include"):
        GetMatchResolutionCaseDetailResult(
            case=case,
            revisions=(revision,),
            revision_evaluations=(),
            current_assertions=(),
            revision_assertions=(),
            current_field_assessments=(),
            revision_field_assessments=((),),
            acquisition_attempts=(),
            total_revision_count=1,
            history_limit=10,
            history_offset=0,
            total_acquisition_attempt_count=0,
            attempt_limit=10,
            attempt_offset=0,
        )


def test_detail_result_rejects_evaluation_that_does_not_match_revision_id() -> None:
    case = make_case()
    revision = make_revision(case)
    unrelated_evaluation = OpportunityMatchEvaluation.create(
        candidate=case.current_evaluation.candidate,
        status=OpportunityMatchEvaluationStatus.UNCERTAIN,
        suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=case.current_evaluation.basis,
        rationale="A distinct evaluation snapshot.",
        compared_source_item_count=3,
        evaluated_at=NOW,
    )

    with pytest.raises(ValueError, match="does not match its case revision"):
        GetMatchResolutionCaseDetailResult(
            case=case,
            revisions=(revision,),
            revision_evaluations=(unrelated_evaluation,),
            current_assertions=(make_assertion_detail(case),),
            revision_assertions=((make_assertion_detail(case),),),
            current_field_assessments=make_field_assessment_details(case),
            revision_field_assessments=(make_field_assessment_details(case),),
            acquisition_attempts=(),
            total_revision_count=1,
            history_limit=10,
            history_offset=0,
            total_acquisition_attempt_count=0,
            attempt_limit=10,
            attempt_offset=0,
        )


def test_detail_result_rejects_trace_not_referenced_by_historical_evaluation() -> None:
    case = make_case()
    revision = make_revision(case)
    current_basis = case.current_evaluation.basis[0]
    historical_evaluation = OpportunityMatchEvaluation.create(
        candidate=case.current_evaluation.candidate,
        status=OpportunityMatchEvaluationStatus.UNCERTAIN,
        suggested_outcome=MatchOutcome.UNCERTAIN_MATCH,
        basis=(
            MatchBasis(
                criterion=current_basis.criterion,
                assertion_ids=(new_entity_id(),),
                explanation="A new immutable evidence reference for this revision.",
            ),
        ),
        rationale="A distinct historical evidence evaluation.",
        compared_source_item_count=2,
        evaluated_at=NOW,
    )
    historical_revision = replace(
        revision,
        evaluation_id=historical_evaluation.evaluation_id,
    )

    with pytest.raises(ValueError, match="Historical evaluation assertion trace is incomplete"):
        GetMatchResolutionCaseDetailResult(
            case=case,
            revisions=(historical_revision,),
            revision_evaluations=(historical_evaluation,),
            current_assertions=(make_assertion_detail(case),),
            revision_assertions=((make_assertion_detail(case),),),
            current_field_assessments=make_field_assessment_details(case),
            revision_field_assessments=(make_field_assessment_details(case),),
            acquisition_attempts=(),
            total_revision_count=1,
            history_limit=10,
            history_offset=0,
            total_acquisition_attempt_count=0,
            attempt_limit=10,
            attempt_offset=0,
        )
