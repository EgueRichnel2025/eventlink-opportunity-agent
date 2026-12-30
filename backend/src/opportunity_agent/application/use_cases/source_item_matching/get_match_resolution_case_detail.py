"""Read one owner-authorized identity-resolution case and its immutable audit trail."""

from opportunity_agent.application.contracts.queries.get_match_resolution_case_detail import (
    GetMatchResolutionCaseDetailQuery,
)
from opportunity_agent.application.contracts.results.match_resolution_case_detail_results import (
    GetMatchResolutionCaseDetailResult,
    MatchResolutionCaseAssertionDetail,
    MatchResolutionCaseFieldAssessmentDetail,
)
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.ports.security.source_governance_authorizer import (
    SourceGovernanceAuthorizer,
)
from opportunity_agent.application.ports.transactions.matching_unit_of_work import (
    MatchingUnitOfWork,
)
from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)
from opportunity_agent.domain.shared.identifiers import EntityId


def _evaluation_assertion_ids(
    evaluation: OpportunityMatchEvaluation,
) -> tuple[EntityId, ...]:
    """Return unique assertion identifiers in the immutable basis order."""
    return tuple(
        dict.fromkeys(
            identifier for basis in evaluation.basis for identifier in basis.assertion_ids
        )
    )


class GetMatchResolutionCaseDetail:
    """Return a case snapshot, paginated audit history and acquisition attempts."""

    def __init__(
        self,
        unit_of_work: MatchingUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def execute(
        self,
        query: GetMatchResolutionCaseDetailQuery,
        *,
        actor: AuthenticatedActor,
    ) -> GetMatchResolutionCaseDetailResult:
        """Authorize before database access and do not mutate case or acquisition state."""
        self._authorizer.require_permission(
            actor,
            SourceGovernancePermission.VIEW_MATCH_RESOLUTION_CASES,
        )
        async with self._unit_of_work as transaction:
            case = await transaction.match_resolution_cases.get_by_id(query.case_id)
            if case is None:
                return GetMatchResolutionCaseDetailResult(
                    case=None,
                    revisions=(),
                    revision_evaluations=(),
                    current_assertions=(),
                    revision_assertions=(),
                    current_field_assessments=(),
                    revision_field_assessments=(),
                    acquisition_attempts=(),
                    total_revision_count=0,
                    history_limit=query.history_limit,
                    history_offset=query.history_offset,
                    total_acquisition_attempt_count=0,
                    attempt_limit=query.attempt_limit,
                    attempt_offset=query.attempt_offset,
                )
            revisions = await transaction.match_resolution_cases.list_revisions(
                query.case_id,
                limit=query.history_limit,
                offset=query.history_offset,
            )
            total_revision_count = await transaction.match_resolution_cases.count_revisions(
                query.case_id
            )
            revision_evaluations = await transaction.match_evaluations.get_many_by_ids(
                tuple(revision.evaluation_id for revision in revisions)
            )
            all_evaluations = (case.current_evaluation, *revision_evaluations)
            all_assertion_ids = tuple(
                dict.fromkeys(
                    identifier
                    for evaluation in all_evaluations
                    for identifier in _evaluation_assertion_ids(evaluation)
                )
            )
            assertions = await transaction.source_assertions.list_assertions_by_ids(
                all_assertion_ids
            )
            field_assessments = (
                await transaction.source_assertions.list_field_assessments_by_assertion_ids(
                    all_assertion_ids
                )
            )
            source_references = tuple(
                dict.fromkeys(
                    [
                        (assertion.source_item_id, assertion.source_item_version)
                        for assertion in assertions
                    ]
                    + [
                        (assessment.source_item_id, assessment.source_item_version)
                        for assessment in field_assessments
                    ]
                )
            )
            source_items = await transaction.source_items.get_versions(source_references)
            source_items_by_reference = {
                (item.source_item_id, item.version): item for item in source_items
            }
            assertions_by_id = {
                assertion.assertion_id: MatchResolutionCaseAssertionDetail(
                    assertion=assertion,
                    source_item=source_items_by_reference[
                        (assertion.source_item_id, assertion.source_item_version)
                    ],
                )
                for assertion in assertions
            }
            current_assertions = tuple(
                assertions_by_id[identifier]
                for identifier in _evaluation_assertion_ids(case.current_evaluation)
            )
            revision_assertions = tuple(
                tuple(
                    assertions_by_id[identifier]
                    for identifier in _evaluation_assertion_ids(evaluation)
                )
                for evaluation in revision_evaluations
            )
            field_assessment_details = tuple(
                MatchResolutionCaseFieldAssessmentDetail(
                    field_assessment=assessment,
                    source_item=source_items_by_reference[
                        (assessment.source_item_id, assessment.source_item_version)
                    ],
                )
                for assessment in field_assessments
            )

            def evaluation_batch_keys(
                evaluation: OpportunityMatchEvaluation,
            ) -> set[tuple[EntityId, int, str, str, str]]:
                return {
                    (
                        assertion.source_item_id,
                        assertion.source_item_version,
                        assertion.analyzer_version,
                        assertion.prompt_version,
                        assertion.schema_version,
                    )
                    for identifier in _evaluation_assertion_ids(evaluation)
                    for assertion in (assertions_by_id[identifier].assertion,)
                }

            def field_assessments_for(
                evaluation: OpportunityMatchEvaluation,
            ) -> tuple[MatchResolutionCaseFieldAssessmentDetail, ...]:
                batch_keys = evaluation_batch_keys(evaluation)
                return tuple(
                    detail
                    for detail in field_assessment_details
                    if (
                        detail.field_assessment.source_item_id,
                        detail.field_assessment.source_item_version,
                        detail.field_assessment.analyzer_version,
                        detail.field_assessment.prompt_version,
                        detail.field_assessment.schema_version,
                    )
                    in batch_keys
                )

            current_field_assessments = field_assessments_for(case.current_evaluation)
            revision_field_assessments = tuple(
                field_assessments_for(evaluation) for evaluation in revision_evaluations
            )
            acquisition_attempts = (
                await transaction.match_resolution_acquisition_attempts.list_for_case(
                    query.case_id,
                    limit=query.attempt_limit,
                    offset=query.attempt_offset,
                )
            )
            total_acquisition_attempt_count = (
                await transaction.match_resolution_acquisition_attempts.count_for_case(
                    query.case_id
                )
            )
        return GetMatchResolutionCaseDetailResult(
            case=case,
            revisions=revisions,
            revision_evaluations=revision_evaluations,
            current_assertions=current_assertions,
            revision_assertions=revision_assertions,
            current_field_assessments=current_field_assessments,
            revision_field_assessments=revision_field_assessments,
            acquisition_attempts=acquisition_attempts,
            total_revision_count=total_revision_count,
            history_limit=query.history_limit,
            history_offset=query.history_offset,
            total_acquisition_attempt_count=total_acquisition_attempt_count,
            attempt_limit=query.attempt_limit,
            attempt_offset=query.attempt_offset,
        )


__all__ = ["GetMatchResolutionCaseDetail"]
