"""Application result for one case, lifecycle history and acquisition attempts."""

from dataclasses import dataclass

from opportunity_agent.domain.assertions.entities.extracted_assertion import ExtractedAssertion
from opportunity_agent.domain.assertions.entities.source_field_assessment import (
    SourceFieldAssessment,
)
from opportunity_agent.domain.matching.entities.match_resolution_acquisition_attempt import (
    MatchResolutionAcquisitionAttempt,
)
from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)
from opportunity_agent.domain.matching.entities.opportunity_match_resolution_case import (
    OpportunityMatchResolutionCase,
)
from opportunity_agent.domain.matching.entities.opportunity_match_resolution_case_revision import (
    OpportunityMatchResolutionCaseRevision,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_items.entities.source_item import SourceItem


@dataclass(frozen=True, slots=True)
class MatchResolutionCaseAssertionDetail:
    """One assertion joined to its exact immutable source publication version."""

    assertion: ExtractedAssertion
    source_item: SourceItem

    def __post_init__(self) -> None:
        if (
            type(self.assertion) is not ExtractedAssertion
            or type(self.source_item) is not SourceItem
        ):
            raise ValueError("Case assertion detail requires an assertion and source item.")
        if (
            self.assertion.source_item_id != self.source_item.source_item_id
            or self.assertion.source_item_version != self.source_item.version
        ):
            raise ValueError("Case assertion detail must use the exact referenced source version.")


@dataclass(frozen=True, slots=True)
class MatchResolutionCaseFieldAssessmentDetail:
    """One complete field outcome joined to its exact immutable source version."""

    field_assessment: SourceFieldAssessment
    source_item: SourceItem

    def __post_init__(self) -> None:
        if (
            type(self.field_assessment) is not SourceFieldAssessment
            or type(self.source_item) is not SourceItem
        ):
            raise ValueError("Case field assessment requires a versioned outcome and source item.")
        if (
            self.field_assessment.source_item_id != self.source_item.source_item_id
            or self.field_assessment.source_item_version != self.source_item.version
        ):
            raise ValueError("Case field assessment must use the exact referenced source version.")


@dataclass(frozen=True, slots=True)
class GetMatchResolutionCaseDetailResult:
    """Read-only case snapshot with a page of revisions and all bounded attempts."""

    case: OpportunityMatchResolutionCase | None
    revisions: tuple[OpportunityMatchResolutionCaseRevision, ...]
    revision_evaluations: tuple[OpportunityMatchEvaluation, ...]
    current_assertions: tuple[MatchResolutionCaseAssertionDetail, ...]
    revision_assertions: tuple[tuple[MatchResolutionCaseAssertionDetail, ...], ...]
    current_field_assessments: tuple[MatchResolutionCaseFieldAssessmentDetail, ...]
    revision_field_assessments: tuple[tuple[MatchResolutionCaseFieldAssessmentDetail, ...], ...]
    acquisition_attempts: tuple[MatchResolutionAcquisitionAttempt, ...]
    total_revision_count: int
    history_limit: int
    history_offset: int
    total_acquisition_attempt_count: int
    attempt_limit: int
    attempt_offset: int

    def __post_init__(self) -> None:
        if self.total_revision_count < 0:
            raise ValueError("Resolution case revision total cannot be negative.")
        if self.history_limit < 1 or self.history_offset < 0:
            raise ValueError("Resolution case history pagination is invalid.")
        if self.total_acquisition_attempt_count < 0:
            raise ValueError("Resolution case acquisition total cannot be negative.")
        if self.attempt_limit < 1 or self.attempt_offset < 0:
            raise ValueError("Resolution case acquisition pagination is invalid.")
        if len(self.acquisition_attempts) > self.attempt_limit:
            raise ValueError("Resolution case acquisition page exceeds its requested limit.")
        if self.total_acquisition_attempt_count < len(self.acquisition_attempts):
            raise ValueError("Resolution case acquisition total cannot be smaller than its page.")
        if len(self.revisions) > self.history_limit:
            raise ValueError("Resolution case history exceeds the requested page size.")
        if self.total_revision_count < len(self.revisions):
            raise ValueError("Resolution case revision total cannot be smaller than its page.")
        if self.case is None and (
            self.revisions
            or self.revision_evaluations
            or self.current_assertions
            or self.revision_assertions
            or self.current_field_assessments
            or self.revision_field_assessments
            or self.acquisition_attempts
            or self.total_revision_count != 0
            or self.total_acquisition_attempt_count != 0
        ):
            raise ValueError("A missing resolution case cannot contain audit history.")
        if len(self.revision_evaluations) != len(self.revisions):
            raise ValueError("Every case revision must include its historical evaluation.")
        if len(self.revision_assertions) != len(self.revisions):
            raise ValueError("Every case revision must include its assertion trace page.")
        if len(self.revision_field_assessments) != len(self.revisions):
            raise ValueError("Every case revision must include its field assessment trace.")
        if len(self.revisions) > 1 and any(
            earlier.revision >= later.revision
            for earlier, later in zip(self.revisions, self.revisions[1:], strict=False)
        ):
            raise ValueError("Case revisions must be ordered by increasing revision number.")

        def batch_keys(
            details: tuple[MatchResolutionCaseAssertionDetail, ...],
        ) -> set[tuple[EntityId, int, str, str, str]]:
            return {
                (
                    item.assertion.source_item_id,
                    item.assertion.source_item_version,
                    item.assertion.analyzer_version,
                    item.assertion.prompt_version,
                    item.assertion.schema_version,
                )
                for item in details
            }

        def validate_assessment_batches(
            assertion_details: tuple[MatchResolutionCaseAssertionDetail, ...],
            assessment_details: tuple[MatchResolutionCaseFieldAssessmentDetail, ...],
        ) -> None:
            expected = batch_keys(assertion_details)
            actual = {
                (
                    item.field_assessment.source_item_id,
                    item.field_assessment.source_item_version,
                    item.field_assessment.analyzer_version,
                    item.field_assessment.prompt_version,
                    item.field_assessment.schema_version,
                )
                for item in assessment_details
            }
            if actual != expected:
                raise ValueError(
                    "Field assessment trace does not cover the exact assertion extraction batches."
                )
            unique_fields = {
                (
                    item.field_assessment.source_item_id,
                    item.field_assessment.source_item_version,
                    item.field_assessment.analyzer_version,
                    item.field_assessment.prompt_version,
                    item.field_assessment.schema_version,
                    item.field_assessment.assessment.field_path,
                )
                for item in assessment_details
            }
            if len(unique_fields) != len(assessment_details):
                raise ValueError("Field assessment trace contains a duplicate field outcome.")

        if self.case is not None:
            if self.total_revision_count != self.case.revision:
                raise ValueError("Resolution case revision total must match its current revision.")
            if any(revision.case_id != self.case.case_id for revision in self.revisions):
                raise ValueError("Resolution case history contains a revision from another case.")
            expected_current_ids = {
                identifier
                for basis in self.case.current_evaluation.basis
                for identifier in basis.assertion_ids
            }
            actual_current_ids = {item.assertion.assertion_id for item in self.current_assertions}
            if actual_current_ids != expected_current_ids:
                raise ValueError(
                    "Current evaluation assertion trace is incomplete or contains extras."
                )
            validate_assessment_batches(self.current_assertions, self.current_field_assessments)
            for revision, evaluation, assertion_details, field_assessment_details in zip(
                self.revisions,
                self.revision_evaluations,
                self.revision_assertions,
                self.revision_field_assessments,
                strict=True,
            ):
                if revision.evaluation_id != evaluation.evaluation_id:
                    raise ValueError("Historical evaluation does not match its case revision.")
                expected_assertion_ids = {
                    identifier for basis in evaluation.basis for identifier in basis.assertion_ids
                }
                actual_assertion_ids = {item.assertion.assertion_id for item in assertion_details}
                if actual_assertion_ids != expected_assertion_ids:
                    raise ValueError(
                        "Historical evaluation assertion trace is incomplete or has extras."
                    )
                validate_assessment_batches(assertion_details, field_assessment_details)
                candidate = evaluation.candidate
                current_candidate = self.case.current_evaluation.candidate
                if (
                    candidate.source_item_id != current_candidate.source_item_id
                    or candidate.source_item_version != current_candidate.source_item_version
                    or candidate.opportunity_id != current_candidate.opportunity_id
                    or candidate.opportunity_version != current_candidate.opportunity_version
                ):
                    raise ValueError("Historical evaluation belongs to another candidate pair.")
            if any(attempt.case_id != self.case.case_id for attempt in self.acquisition_attempts):
                raise ValueError("Resolution case history contains an attempt from another case.")


__all__ = [
    "GetMatchResolutionCaseDetailResult",
    "MatchResolutionCaseAssertionDetail",
    "MatchResolutionCaseFieldAssessmentDetail",
]
