"""Stable, framework-independent errors raised by domain rules."""


class DomainError(Exception):
    """Base class for expected domain failures."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class InvalidValueObject(DomainError):
    """Raised when a value object cannot represent the supplied value."""

    def __init__(self, message: str) -> None:
        super().__init__("INVALID_VALUE_OBJECT", message)


class InvariantViolation(DomainError):
    """Raised when an entity or policy invariant would be violated."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(code, message)
