"""Application tests for preflight source authorization decisions."""

from datetime import UTC, datetime, timedelta

from opportunity_agent.application.contracts.commands import EvaluateSourceUsageCommand
from opportunity_agent.application.use_cases.source_governance import EvaluateSourceUsage
from opportunity_agent.domain.shared.identifiers import new_entity_id
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.value_objects.approved_scope import (
    ApprovedScope,
    ApprovedUse,
)
from opportunity_agent.domain.source_governance.value_objects.source_access_status import (
    GovernanceStatus,
    OperationalStatus,
    SourceAccessMethod,
    SourceOperation,
)

NOW = datetime(2026, 12, 14, 16, 0, tzinfo=UTC)


def authorization_for(
    source_id,
    *,
    operation: SourceOperation = SourceOperation.FETCH_DETAILS,
    due_at: datetime | None = NOW + timedelta(days=30),
) -> SourceAuthorization:
    return SourceAuthorization(
        source_id=source_id,
        source_name="Approved test source",
        governance_status=GovernanceStatus.APPROVED,
        approved_scope=ApprovedScope(
            uses=frozenset(
                {
                    ApprovedUse(
                        access_method=SourceAccessMethod.PUBLIC_FEED,
                        operation=operation,
                        content_type="text/html",
                        purpose="opportunity_discovery",
                    )
                }
            )
        ),
        policy_reference="https://example.org/terms",
        policy_version="test-v1",
        reviewed_at=NOW - timedelta(days=1),
        review_due_at=due_at,
    )


def command(
    source_id,
    authorization: SourceAuthorization | None,
    *,
    operation: SourceOperation = SourceOperation.FETCH_DETAILS,
    operational_status: OperationalStatus | None = OperationalStatus.ENABLED,
    content_type: str | None = "text/html",
) -> EvaluateSourceUsageCommand:
    return EvaluateSourceUsageCommand(
        source_id=source_id,
        authorization=authorization,
        operational_status=operational_status,
        access_method=SourceAccessMethod.PUBLIC_FEED,
        operation=operation,
        content_type=content_type,
        purpose="opportunity_discovery",
    )


def test_authorized_fetch_is_allowed() -> None:
    source_id = new_entity_id()
    result = EvaluateSourceUsage().execute(command(source_id, authorization_for(source_id)))

    assert result.source_id == source_id
    assert result.decision.allowed
    assert result.decision.denial_reason is None


def test_missing_authorization_is_denied() -> None:
    result = EvaluateSourceUsage().execute(command(new_entity_id(), None))

    assert not result.decision.allowed
    assert result.decision.denial_reason.value == "AUTHORIZATION_MISSING"


def test_authorization_for_another_source_is_denied() -> None:
    requested_source = new_entity_id()
    result = EvaluateSourceUsage().execute(
        command(requested_source, authorization_for(new_entity_id()))
    )

    assert result.decision.denial_reason.value == "AUTHORIZATION_SOURCE_MISMATCH"


def test_fetch_is_denied_when_connector_is_not_enabled() -> None:
    source_id = new_entity_id()
    result = EvaluateSourceUsage().execute(
        command(
            source_id,
            authorization_for(source_id),
            operational_status=OperationalStatus.UNAVAILABLE,
        )
    )

    assert result.decision.denial_reason.value == "SOURCE_NOT_OPERATIONAL"


def test_storage_permission_does_not_depend_on_connector_availability() -> None:
    source_id = new_entity_id()
    result = EvaluateSourceUsage().execute(
        command(
            source_id,
            authorization_for(source_id, operation=SourceOperation.STORE_CONTENT),
            operation=SourceOperation.STORE_CONTENT,
            operational_status=OperationalStatus.UNAVAILABLE,
        )
    )

    assert result.decision.allowed


def test_review_overdue_or_unapproved_scope_is_denied() -> None:
    source_id = new_entity_id()
    result = EvaluateSourceUsage().execute(
        command(
            source_id,
            authorization_for(source_id, due_at=datetime.now(UTC) - timedelta(seconds=1)),
        )
    )

    assert result.decision.denial_reason.value == "REVIEW_OVERDUE"
