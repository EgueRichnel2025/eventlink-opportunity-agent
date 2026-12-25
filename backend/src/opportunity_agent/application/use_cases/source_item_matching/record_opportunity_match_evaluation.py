"""Persist candidate evidence evaluations idempotently without deciding identity."""

from opportunity_agent.application.contracts.commands.record_opportunity_match_evaluation import (
    RecordOpportunityMatchEvaluationCommand,
)
from opportunity_agent.application.contracts.results.match_evaluation_results import (
    RecordOpportunityMatchEvaluationResult,
)
from opportunity_agent.application.ports.transactions.matching_unit_of_work import (
    MatchingUnitOfWork,
)
from opportunity_agent.domain.matching.entities.opportunity_match_evaluation import (
    OpportunityMatchEvaluation,
)


class RecordOpportunityMatchEvaluation:
    """Record an append-only evaluation, deduplicated by its evidence fingerprint."""

    def __init__(self, unit_of_work: MatchingUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: RecordOpportunityMatchEvaluationCommand,
    ) -> RecordOpportunityMatchEvaluationResult:
        result = command.evaluation
        evaluation = OpportunityMatchEvaluation.create(
            candidate=result.candidate,
            status=result.status,
            suggested_outcome=result.suggested_outcome,
            basis=result.basis,
            rationale=result.rationale,
            compared_source_item_count=result.compared_source_item_count,
            evaluated_at=command.evaluated_at,
            evaluation_version=command.evaluation_version,
        )

        async with self._unit_of_work as transaction:
            existing = await transaction.match_evaluations.find_by_fingerprint(
                evaluation.fingerprint
            )
            if existing is not None:
                return RecordOpportunityMatchEvaluationResult(
                    evaluation=existing,
                    already_recorded=True,
                )

            inserted = await transaction.match_evaluations.add_if_absent(evaluation)
            if not inserted:
                existing = await transaction.match_evaluations.find_by_fingerprint(
                    evaluation.fingerprint
                )
                if existing is None:
                    raise RuntimeError(
                        "A conflicting evaluation fingerprint was not visible after insert."
                    )
                return RecordOpportunityMatchEvaluationResult(
                    evaluation=existing,
                    already_recorded=True,
                )

            await transaction.commit()

        return RecordOpportunityMatchEvaluationResult(
            evaluation=evaluation,
            already_recorded=False,
        )
