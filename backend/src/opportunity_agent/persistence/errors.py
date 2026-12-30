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


class SourceItemIdentityConflict(PersistenceError):
    """Raised when another transaction already registered the same source-scoped identity."""

    def __init__(self) -> None:
        super().__init__(
            "SOURCE_ITEM_IDENTITY_CONFLICT",
            "A source item with the same source-scoped publication identity already exists.",
        )


class SourceItemIdentityAmbiguity(PersistenceError):
    """Raised when the supplied source identity matches multiple stored publications."""

    def __init__(self) -> None:
        super().__init__(
            "SOURCE_ITEM_IDENTITY_AMBIGUOUS",
            "The source identity matches multiple publications and cannot be resolved safely.",
        )


class PersistenceResourceNotFound(PersistenceError):
    """Raised when a versioned persistence write refers to a missing aggregate."""

    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(
            "PERSISTENCE_RESOURCE_NOT_FOUND",
            f"{resource} with identifier {identifier} was not found.",
        )
        self.resource = resource
        self.identifier = identifier


class SourceAuthorizationConflict(PersistenceError):
    """Raised when a source authorization is already registered or its state is stale."""

    def __init__(self) -> None:
        super().__init__(
            "SOURCE_AUTHORIZATION_CONFLICT",
            "The source authorization already exists or changed before the requested revision.",
        )


class OpportunityValidationProfileConflict(PersistenceError):
    """Raised when a profile identity or approved category/context is already active."""

    def __init__(self) -> None:
        super().__init__(
            "OPPORTUNITY_VALIDATION_PROFILE_CONFLICT",
            "The validation profile already exists or conflicts with the current approved profile.",
        )


class SourceItemValidationIdempotencyConflict(PersistenceError):
    """Raised when one deterministic evaluation key resolves to different decision data."""

    def __init__(self) -> None:
        super().__init__(
            "SOURCE_ITEM_VALIDATION_IDEMPOTENCY_CONFLICT",
            "The source-item validation key already exists with different decision data.",
        )


class SourceItemDeduplicationIdempotencyConflict(PersistenceError):
    """One deterministic deduplication key resolved to different decision data."""

    def __init__(self) -> None:
        super().__init__(
            "SOURCE_ITEM_DEDUPLICATION_IDEMPOTENCY_CONFLICT",
            "The Source Item deduplication key already exists with different decision data.",
        )
