"""Expected write conflicts exposed by application-owned repository ports."""


class RepositoryConcurrencyConflict(Exception):
    """Raised when a repository write loses a concurrent revision race."""
