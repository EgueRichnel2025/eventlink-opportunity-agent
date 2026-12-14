"""Release one active pair constraint after a controlled human re-evaluation."""

from opportunity_agent.application.contracts.commands.release_cannot_link_constraint import (
    ReleaseCannotLinkConstraintCommand,
)
from opportunity_agent.application.contracts.results.match_decision_results import (
    ReleaseCannotLinkConstraintResult,
)
from opportunity_agent.application.errors.application_error import ApplicationResourceNotFound
from opportunity_agent.application.ports.transactions.matching_unit_of_work import (
    MatchingUnitOfWork,
)
from opportunity_agent.domain.matching.entities.cannot_link_constraint import (
    CannotLinkConstraint,
    ConstraintStatus,
)
from opportunity_agent.domain.matching.entities.opportunity_match_decision import (
    OpportunityMatchDecision,
)
from opportunity_agent.domain.matching.value_objects.decision_authority import DecisionAuthority
from opportunity_agent.domain.matching.value_objects.match_outcome import MatchOutcome
from opportunity_agent.domain.shared.errors import InvariantViolation


class ReleaseCannotLinkConstraint:
    """Coordinate human re-evaluation, immutable revision and atomic audit records."""

    def __init__(self, unit_of_work: MatchingUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: ReleaseCannotLinkConstraintCommand,
    ) -> ReleaseCannotLinkConstraintResult:
        """Release exactly one current active constraint after decisive human review."""
        async with self._unit_of_work as transaction:
            current = await transaction.cannot_link_constraints.get_current(command.constraint_id)
            if current is None:
                raise ApplicationResourceNotFound(
                    "CannotLinkConstraint",
                    str(command.constraint_id),
                )
            if current.status is not ConstraintStatus.ACTIVE:
                raise InvariantViolation(
                    "CANNOT_LINK_CONSTRAINT_NOT_ACTIVE",
                    "Only the current active cannot-link constraint can be re-evaluated "
                    "for release.",
                )
            if command.reviewed_by.strip() == "":
                raise InvariantViolation(
                    "CONSTRAINT_RELEASE_REQUIRES_REVIEWER",
                    "A cannot-link constraint release must record the human reviewer.",
                )

            active_constraints = await transaction.cannot_link_constraints.list_active_for_pair(
                current.opportunity_a_id,
                current.opportunity_b_id,
            )
            if (
                len(active_constraints) != 1
                or active_constraints[0].constraint_id != current.constraint_id
                or active_constraints[0].revision_id != current.revision_id
            ):
                raise InvariantViolation(
                    "CANNOT_LINK_CONSTRAINT_REVISION_NOT_CURRENT",
                    "The selected constraint must be the single current active revision "
                    "for its pair.",
                )

            # This is the sole controlled exception to the active-pair block:
            # the command loads the exact current constraint, records a human
            # re-evaluation for that pair, then requires the domain release policy.
            decision = OpportunityMatchDecision.create(
                opportunity_a_id=current.opportunity_a_id,
                opportunity_b_id=current.opportunity_b_id,
                outcome=MatchOutcome.SAME_OPPORTUNITY,
                basis=command.basis,
                rationale=command.rationale,
                decided_by=command.reviewed_by,
                authority=DecisionAuthority.HUMAN_REVIEW,
                at=command.decided_at,
                cannot_link_constraints=(),
            )
            released = CannotLinkConstraint.release(
                current,
                reevaluation=decision,
                rationale=command.rationale,
                at=command.released_at,
            )
            await transaction.match_decisions.add(decision)
            await transaction.cannot_link_constraints.add_revision(
                released,
                expected_previous_revision_id=current.revision_id,
            )
            await transaction.commit()

        return ReleaseCannotLinkConstraintResult(
            decision=decision,
            released_constraint=released,
        )
