"""Authenticated project-owner operations for the source governance lifecycle."""

from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands.manage_source_governance import (
    ApproveSourceCommand,
    RegisterSourceCommand,
    RejectSourceCommand,
    RequestSourceReviewCommand,
    SuspendSourceCommand,
)
from opportunity_agent.application.contracts.commands.record_source_authorization_revision import (
    RecordSourceAuthorizationRevisionCommand,
)
from opportunity_agent.application.contracts.results import SourceGovernanceAdministrationResult
from opportunity_agent.application.contracts.security.authenticated_actor import (
    AuthenticatedActor,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import (
    ApplicationResourceNotFound,
    SourceGovernanceTransitionDenied,
)
from opportunity_agent.application.ports.security.source_governance_authorizer import (
    SourceGovernanceAuthorizer,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.entities.source_authorization_revision import (
    SourceAuthorizationRevision,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
)

from .record_source_authorization_revision import RecordSourceAuthorizationRevision


class ManageSourceGovernance:
    """Expose explicit source lifecycle actions behind the configured project-owner check.

    The service creates audit revisions itself. Callers cannot choose the actor reference,
    revision number, or recorded timestamp; these are derived from the authenticated actor,
    current registry state, and the service clock.
    """

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer
        self._record_revision = RecordSourceAuthorizationRevision(unit_of_work, authorizer)

    async def register_source(
        self,
        command: RegisterSourceCommand,
    ) -> SourceGovernanceAdministrationResult:
        """Register a source in review-required state; this never grants access."""
        authorization = SourceAuthorization.register(command.source_name)
        revision = self._make_revision(
            authorization=authorization,
            version=1,
            actor=command.actor,
            reason=command.change_reason,
        )
        result = await self._record_revision.execute(
            RecordSourceAuthorizationRevisionCommand(
                revision=revision,
                actor=command.actor,
            )
        )
        return SourceGovernanceAdministrationResult(revision=result.revision)

    async def approve_source(
        self,
        command: ApproveSourceCommand,
    ) -> SourceGovernanceAdministrationResult:
        """Approve an explicit scope after reading the current registry decision."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.APPROVE_SOURCE,
        )
        current = await self._get_current(command.source_id)
        if current.authorization.governance_status is GovernanceStatus.REJECTED:
            raise SourceGovernanceTransitionDenied("REJECTED_SOURCE_CANNOT_BE_REAPPROVED")
        now = datetime.now(UTC)
        authorization = current.authorization.approve(
            scope=command.approved_scope,
            approved_hosts=command.approved_hosts,
            authoritative_fields=command.authoritative_fields,
            policy_reference=command.policy_reference,
            policy_version=command.policy_version,
            reviewed_at=now,
            review_due_at=command.review_due_at,
        )
        return await self._append_revision(
            authorization=authorization,
            current=current,
            actor=command.actor,
            reason=command.change_reason,
        )

    async def request_review(
        self,
        command: RequestSourceReviewCommand,
    ) -> SourceGovernanceAdministrationResult:
        """Revoke current usage permissions by returning the source to review."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.REQUEST_SOURCE_REVIEW,
        )
        current = await self._get_current(command.source_id)
        if current.authorization.governance_status in {
            GovernanceStatus.REVIEW_REQUIRED,
            GovernanceStatus.REJECTED,
        }:
            raise SourceGovernanceTransitionDenied("SOURCE_IS_ALREADY_REVIEW_REQUIRED_OR_REJECTED")
        return await self._append_revision(
            authorization=current.authorization.require_review(),
            current=current,
            actor=command.actor,
            reason=command.change_reason,
        )

    async def suspend_source(
        self,
        command: SuspendSourceCommand,
    ) -> SourceGovernanceAdministrationResult:
        """Suspend a source immediately while preserving the prior reviewed scope."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.SUSPEND_SOURCE,
        )
        current = await self._get_current(command.source_id)
        if current.authorization.governance_status in {
            GovernanceStatus.SUSPENDED,
            GovernanceStatus.REJECTED,
        }:
            raise SourceGovernanceTransitionDenied("SOURCE_IS_ALREADY_SUSPENDED_OR_REJECTED")
        return await self._append_revision(
            authorization=current.authorization.suspend(),
            current=current,
            actor=command.actor,
            reason=command.change_reason,
        )

    async def reject_source(
        self,
        command: RejectSourceCommand,
    ) -> SourceGovernanceAdministrationResult:
        """Reject a source permanently from the current governance workflow."""
        self._authorizer.require_permission(
            command.actor,
            SourceGovernancePermission.REJECT_SOURCE,
        )
        current = await self._get_current(command.source_id)
        if current.authorization.governance_status is GovernanceStatus.REJECTED:
            raise SourceGovernanceTransitionDenied("SOURCE_IS_ALREADY_REJECTED")
        return await self._append_revision(
            authorization=current.authorization.reject(),
            current=current,
            actor=command.actor,
            reason=command.change_reason,
        )

    async def _get_current(self, source_id: EntityId) -> SourceAuthorizationRevision:
        async with self._unit_of_work as transaction:
            current = await transaction.source_authorizations.get_current(source_id)
            await transaction.commit()
        if current is None:
            raise ApplicationResourceNotFound("SourceAuthorization", str(source_id))
        return current

    async def _append_revision(
        self,
        *,
        authorization: SourceAuthorization,
        current: SourceAuthorizationRevision,
        actor: AuthenticatedActor,
        reason: str,
    ) -> SourceGovernanceAdministrationResult:
        revision = self._make_revision(
            authorization=authorization,
            version=current.version + 1,
            actor=actor,
            reason=reason,
        )
        result = await self._record_revision.execute(
            RecordSourceAuthorizationRevisionCommand(
                revision=revision,
                actor=actor,
                expected_previous_version=current.version,
            )
        )
        return SourceGovernanceAdministrationResult(revision=result.revision)

    @staticmethod
    def _make_revision(
        *,
        authorization: SourceAuthorization,
        version: int,
        actor: AuthenticatedActor,
        reason: str,
    ) -> SourceAuthorizationRevision:
        return SourceAuthorizationRevision(
            authorization=authorization,
            version=version,
            recorded_at=datetime.now(UTC),
            decided_by=actor.audit_reference,
            change_reason=reason,
        )
