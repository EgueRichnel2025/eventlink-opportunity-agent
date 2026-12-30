"""Conservative policy for applying owner-reviewed source field authority declarations."""

from datetime import datetime

from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
)


class SourceFieldAuthorityPolicy:
    """Treat a source as authoritative only under a current explicit field grant."""

    @staticmethod
    def allows(
        authorization: SourceAuthorization | None,
        *,
        category: str,
        field_path: str,
        at: datetime,
    ) -> bool:
        """Require current APPROVED governance and an exact category/field declaration."""
        if at.tzinfo is None or at.utcoffset() is None:
            raise ValueError("Authority policy evaluation time must be timezone-aware.")
        if authorization is None:
            return False
        if authorization.governance_status is not GovernanceStatus.APPROVED:
            return False
        if authorization.reviewed_at is None or authorization.reviewed_at > at:
            return False
        if authorization.review_due_at is not None and authorization.review_due_at <= at:
            return False
        normalized_category = category.strip().casefold()
        normalized_field = field_path.strip()
        return any(
            grant.category == normalized_category and grant.field_path == normalized_field
            for grant in authorization.authoritative_fields
        )


__all__ = ["SourceFieldAuthorityPolicy"]
