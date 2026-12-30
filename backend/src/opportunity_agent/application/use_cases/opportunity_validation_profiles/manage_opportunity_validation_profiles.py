"""Owner-authorized application workflow for versioned validation profiles."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands import (
    ApproveOpportunityValidationProfileCommand,
    CreateOpportunityValidationProfileDraftCommand,
    RetireOpportunityValidationProfileCommand,
    SubmitOpportunityValidationProfileForReviewCommand,
)
from opportunity_agent.application.contracts.results.opportunity_validation_profile_results import (
    OpportunityValidationProfileAdministrationResult,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.application.ports.security.source_governance_authorizer import (
    SourceGovernanceAuthorizer,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.validation.entities.opportunity_validation_profile_revision import (
    OpportunityValidationProfileRevision,
)
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)


class ManageOpportunityValidationProfiles:
    """Manage profile revisions behind the fail-closed project-owner authorizer.

    Creating a profile only creates DRAFT. Approval requires an explicit submission.
    Replacing an existing approved profile retires the old identity and approves the
    replacement in one catalog transaction, preserving one active policy per category
    and context. The use case never seeds defaults or silently changes rule definitions.
    """

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def create_draft(
        self,
        command: CreateOpportunityValidationProfileDraftCommand,
    ) -> OpportunityValidationProfileAdministrationResult:
        """Create a non-effective draft; caller identity is derived from verified actor."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.MANAGE_OPPORTUNITY_VALIDATION_PROFILES,
        )
        revision = OpportunityValidationProfileRevision.create_draft(
            rule_set=command.rule_set,
            context_key=command.context_key,
            at=datetime.now(UTC),
            actor_reference=command.actor.audit_reference,
            reason=command.change_reason,
        )
        async with self._unit_of_work as transaction:
            await transaction.opportunity_validation_profiles.add_initial(revision)
            await transaction.commit()
        return OpportunityValidationProfileAdministrationResult(revision=revision)

    async def submit_for_review(
        self,
        command: SubmitOpportunityValidationProfileForReviewCommand,
    ) -> OpportunityValidationProfileAdministrationResult:
        """Append an IN_REVIEW revision without enabling the profile."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.MANAGE_OPPORTUNITY_VALIDATION_PROFILES,
        )
        async with self._unit_of_work as transaction:
            current = await self._get_current(
                transaction,
                command.profile_id,
            )
            revision = current.submit_for_review(
                at=datetime.now(UTC),
                actor_reference=command.actor.audit_reference,
                reason=command.change_reason,
            )
            await transaction.opportunity_validation_profiles.add_revision(
                revision,
                expected_previous_revision=current.revision,
            )
            await transaction.commit()
        return OpportunityValidationProfileAdministrationResult(revision=revision)

    async def approve(
        self,
        command: ApproveOpportunityValidationProfileCommand,
    ) -> OpportunityValidationProfileAdministrationResult:
        """Approve one submitted profile and retire its predecessor atomically."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.APPROVE_OPPORTUNITY_VALIDATION_PROFILES,
        )
        at = datetime.now(UTC)
        async with self._unit_of_work as transaction:
            current = await self._get_current(transaction, command.profile_id)
            (
                approved_profiles,
                total,
            ) = await transaction.opportunity_validation_profiles.list_current_page(
                category=current.rule_set.category,
                context_key=current.context_key,
                status=OpportunityValidationProfileStatus.APPROVED,
                limit=2,
                offset=0,
            )
            if total > 1:
                raise InvariantViolation(
                    "MULTIPLE_APPROVED_VALIDATION_PROFILES",
                    "More than one approved profile exists for one category/context.",
                )
            if approved_profiles:
                previous = approved_profiles[0]
                retired = previous.retire(
                    at=at,
                    actor_reference=command.actor.audit_reference,
                    reason=(
                        f"Retired because profile {current.profile_id} version "
                        f"{current.rule_set.version} was approved: {command.change_reason.strip()}"
                    ),
                )
                await transaction.opportunity_validation_profiles.add_revision(
                    retired,
                    expected_previous_revision=previous.revision,
                )
            revision = current.approve(
                at=at,
                actor_reference=command.actor.audit_reference,
                reason=command.change_reason,
            )
            await transaction.opportunity_validation_profiles.add_revision(
                revision,
                expected_previous_revision=current.revision,
            )
            await transaction.commit()
        return OpportunityValidationProfileAdministrationResult(revision=revision)

    async def retire(
        self,
        command: RetireOpportunityValidationProfileCommand,
    ) -> OpportunityValidationProfileAdministrationResult:
        """Retire one approved profile and leave its immutable history available."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.MANAGE_OPPORTUNITY_VALIDATION_PROFILES,
        )
        async with self._unit_of_work as transaction:
            current = await self._get_current(transaction, command.profile_id)
            revision = current.retire(
                at=datetime.now(UTC),
                actor_reference=command.actor.audit_reference,
                reason=command.change_reason,
            )
            await transaction.opportunity_validation_profiles.add_revision(
                revision,
                expected_previous_revision=current.revision,
            )
            await transaction.commit()
        return OpportunityValidationProfileAdministrationResult(revision=revision)

    @staticmethod
    async def _get_current(
        transaction: CatalogUnitOfWork,
        profile_id: EntityId,
    ) -> OpportunityValidationProfileRevision:
        current = await transaction.opportunity_validation_profiles.get_current(
            profile_id,
            for_update=True,
        )
        if current is None:
            raise ApplicationResourceNotFound(
                "OpportunityValidationProfile",
                str(profile_id),
            )
        return current


__all__ = ["ManageOpportunityValidationProfiles"]
