"""Application-layer errors independent of domain and transport implementations."""


class ApplicationError(Exception):
    """Base class for expected failures raised while executing application workflows."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class ApplicationResourceNotFound(ApplicationError):
    """Raised when an application command refers to a missing resource."""

    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(
            "APPLICATION_RESOURCE_NOT_FOUND",
            f"{resource} with identifier {identifier} was not found.",
        )
        self.resource = resource
        self.identifier = identifier
