"""Record an audited source authorization decision in the persistent registry."""

from opportunity_agent.application.contracts.commands.record_source_authorization_revision import (
    RecordSourceAuthorizationRevisionCommand,
)
from opportunity_agent.application.contracts.results.source_authorization_results import (
    RecordSourceAuthorizationRevisionResult,
)
from opportunity_agent.application.contracts.security.source_governance_permission import (
    SourceGovernancePermission,
)
from opportunity_agent.application.errors import (
    SourceGovernanceActorMismatch,
    SourceGovernanceTransitionDenied,
)
from opportunity_agent.application.ports.security.source_governance_authorizer import (
    SourceGovernanceAuthorizer,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
)


class RecordSourceAuthorizationRevision:
    """Persist initial registration or append an optimistic, immutable governance revision.

    The actor must be emitted by a trusted authentication adapter. A separate authorizer
    checks the configured project owner before the registry transaction can begin.
    """

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        authorizer: SourceGovernanceAuthorizer,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._authorizer = authorizer

    async def execute(
        self,
        command: RecordSourceAuthorizationRevisionCommand,
    ) -> RecordSourceAuthorizationRevisionResult:
        """Authorize the actor, verify the audit identity, then persist the decision."""
        revision = command.revision
        if revision.decided_by != command.actor.audit_reference:
            raise SourceGovernanceActorMismatch()
        if command.expected_previous_version is None:
            if revision.version != 1 or revision.authorization.governance_status is not (
                GovernanceStatus.REVIEW_REQUIRED
            ):
                raise SourceGovernanceTransitionDenied("INITIAL_REGISTRATION_MUST_REQUIRE_REVIEW")
            permission = SourceGovernancePermission.REGISTER_SOURCE
        else:
            permission_by_status = {
                GovernanceStatus.APPROVED: SourceGovernancePermission.APPROVE_SOURCE,
                GovernanceStatus.REVIEW_REQUIRED: SourceGovernancePermission.REQUEST_SOURCE_REVIEW,
                GovernanceStatus.SUSPENDED: SourceGovernancePermission.SUSPEND_SOURCE,
                GovernanceStatus.REJECTED: SourceGovernancePermission.REJECT_SOURCE,
            }
            permission = permission_by_status[revision.authorization.governance_status]
        self._authorizer.require_permission(command.actor, permission)
        async with self._unit_of_work as transaction:
            if command.expected_previous_version is None:
                await transaction.source_authorizations.add_initial(command.revision)
            else:
                await transaction.source_authorizations.add_revision(
                    command.revision,
                    expected_previous_version=command.expected_previous_version,
                )
            await transaction.commit()
        return RecordSourceAuthorizationRevisionResult(revision=command.revision)
