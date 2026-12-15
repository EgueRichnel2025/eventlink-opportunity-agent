"""Typed failures returned by source connector transport and parsers."""

from opportunity_agent.application.errors.application_error import ApplicationError
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)


class SourceConnectorFailure(ApplicationError):
    """Safe, transport-independent connector failure with a persisted health outcome."""

    def __init__(self, *, code: str, operational_status: OperationalStatus) -> None:
        super().__init__(code, "The source connector request could not be completed.")
        self.operational_status = operational_status
