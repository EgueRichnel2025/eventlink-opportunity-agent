"""Typed, non-sensitive failures from external Web search providers."""

from opportunity_agent.application.errors.application_error import ApplicationError
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    OperationalStatus,
)


class WebSearchProviderFailure(ApplicationError):
    """Provider failure with a stable code and safe operational observation."""

    def __init__(self, *, code: str, operational_status: OperationalStatus) -> None:
        super().__init__(code, "The Web search provider request could not be completed.")
        self.operational_status = operational_status


__all__ = ["WebSearchProviderFailure"]
