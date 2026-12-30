"""Expected write conflicts exposed by application-owned repository ports."""


class RepositoryConcurrencyConflict(Exception):
    """Raised when a repository write loses a concurrent revision race."""


class RepositoryIdempotencyConflict(Exception):
    """Raised when an idempotency identifier is reused for different event data."""
