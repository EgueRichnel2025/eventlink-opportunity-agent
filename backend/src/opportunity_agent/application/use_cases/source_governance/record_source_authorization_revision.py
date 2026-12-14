"""Record an audited source authorization decision in the persistent registry."""

from opportunity_agent.application.contracts.commands.record_source_authorization_revision import (
    RecordSourceAuthorizationRevisionCommand,
)
from opportunity_agent.application.contracts.results.source_authorization_results import (
    RecordSourceAuthorizationRevisionResult,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)


class RecordSourceAuthorizationRevision:
    """Persist initial registration or append an optimistic, immutable governance revision.

    This application use case is an internal boundary. Authentication and permission to
    make governance decisions must be established by its calling administrative service.
    """

    def __init__(self, unit_of_work: CatalogUnitOfWork) -> None:
        self._unit_of_work = unit_of_work

    async def execute(
        self,
        command: RecordSourceAuthorizationRevisionCommand,
    ) -> RecordSourceAuthorizationRevisionResult:
        """Save the revision and commit it as one registry transaction."""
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
