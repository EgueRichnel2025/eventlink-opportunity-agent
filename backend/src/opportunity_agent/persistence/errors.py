"""Stable errors raised by PostgreSQL persistence adapters."""


class PersistenceError(Exception):
    """Base class for expected persistence adapter failures."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class PersistenceConcurrencyConflict(PersistenceError):
    """Raised when a versioned write is based on a stale database revision."""

    def __init__(self, message: str) -> None:
        super().__init__("PERSISTENCE_CONCURRENCY_CONFLICT", message)


class ActiveConstraintConflict(PersistenceError):
    """Raised when another transaction already created an active pair constraint."""

    def __init__(self) -> None:
        super().__init__(
            "ACTIVE_CONSTRAINT_CONFLICT",
            "An active cannot-link constraint already exists for this opportunity pair.",
        )


class PersistenceMappingError(PersistenceError):
    """Raised when a stored row cannot be reconstructed as a valid domain value."""

    def __init__(self, message: str) -> None:
        super().__init__("PERSISTENCE_MAPPING_ERROR", message)
