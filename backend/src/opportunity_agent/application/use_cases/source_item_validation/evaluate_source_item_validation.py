"""Transactional evaluation of one exact Source Item before canonical projection."""

from collections.abc import Callable
from datetime import UTC, datetime

from opportunity_agent.application.contracts.commands.evaluate_source_item_validation import (
    EvaluateSourceItemValidationCommand,
)
from opportunity_agent.application.contracts.results.source_item_validation_results import (
    EvaluateSourceItemValidationResult,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.source_governance.policies.source_field_authority_policy import (
    SourceFieldAuthorityPolicy,
)
from opportunity_agent.domain.validation import SourceItemValidationPolicy


class EvaluateSourceItemValidation:
    """Evaluate and append one pre-canonical decision in a single catalog transaction.

    The current Source Item version, assertion batch, approved validation profile, and
    source-governance revision are read from the same database session. A missing profile
    is persisted as NO_APPROVED_PROFILE, never treated as an accepted result.
    """

    def __init__(
        self,
        unit_of_work: CatalogUnitOfWork,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._clock = clock or (lambda: datetime.now(UTC))

    async def execute(
        self,
        command: EvaluateSourceItemValidationCommand,
    ) -> EvaluateSourceItemValidationResult:
        """Evaluate one exact source item and append-or-return its idempotent decision."""
        evaluated_at = self._clock()
        if evaluated_at.tzinfo is None or evaluated_at.utcoffset() is None:
            raise ValueError("Source-item validation clock must return an aware timestamp.")

        async with self._unit_of_work as transaction:
            source_item = await transaction.source_items.get_current(
                command.source_item_id,
                for_update=True,
            )
            if source_item is None:
                raise ApplicationResourceNotFound("SourceItem", str(command.source_item_id))
            if source_item.version != command.source_item_version:
                raise InvariantViolation(
                    "SOURCE_ITEM_VALIDATION_STALE_VERSION",
                    "The requested Source Item version is no longer current.",
                )

            source_fields = await transaction.source_assertions.list_source_field_assessments(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                analyzer_version=command.analyzer_version,
                prompt_version=command.prompt_version,
                schema_version=command.schema_version,
            )
            if not source_fields:
                raise InvariantViolation(
                    "SOURCE_ITEM_VALIDATION_ASSERTION_BATCH_REQUIRED",
                    "The exact Source Item extraction batch must be persisted before validation.",
                )

            authorization_revision = await transaction.source_authorizations.get_current(
                source_item.identity.source_id,
                for_update=True,
            )
            authorization = (
                authorization_revision.authorization if authorization_revision is not None else None
            )
            authorization_version = (
                authorization_revision.version if authorization_revision is not None else None
            )

            profile = await transaction.opportunity_validation_profiles.get_approved(
                category=command.candidate_category,
                context_key=command.context_key,
                at=evaluated_at,
                for_update=True,
            )
            authoritative_fields: set[str] = set()
            if profile is not None:
                for source_field in source_fields:
                    if source_field.assessment.status is not AssertionStatus.EXPLICIT:
                        continue
                    if SourceFieldAuthorityPolicy.allows(
                        authorization,
                        category=profile.rule_set.category,
                        field_path=source_field.assessment.field_path,
                        at=evaluated_at,
                    ):
                        authoritative_fields.add(source_field.assessment.field_path)

            assessment = SourceItemValidationPolicy.evaluate(
                source_item=source_item,
                candidate_category=command.candidate_category,
                context_key=command.context_key,
                source_assessments=source_fields,
                validation_profile=profile,
                source_authorization_version=authorization_version,
                authoritative_field_paths=authoritative_fields,
                evaluated_at=evaluated_at,
            )
            persisted, created = await transaction.source_item_validation_assessments.add_or_get(
                assessment
            )
            await transaction.commit()

        return EvaluateSourceItemValidationResult(
            assessment=persisted,
            created=created,
        )


__all__ = ["EvaluateSourceItemValidation"]
