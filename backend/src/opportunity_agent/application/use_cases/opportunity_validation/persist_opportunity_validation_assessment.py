"""Validate provenance and append a version-bound opportunity assessment."""

from opportunity_agent.application.contracts.commands import (
    PersistOpportunityValidationAssessmentCommand,
)
from opportunity_agent.application.contracts.results import (
    PersistOpportunityValidationAssessmentResult,
)
from opportunity_agent.application.errors import ApplicationResourceNotFound
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.application.ports.transactions.source_assertion_unit_of_work import (
    SourceAssertionUnitOfWork,
)
from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus
from opportunity_agent.domain.shared.errors import InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_governance.entities.source_authorization import (
    SourceAuthorization,
)
from opportunity_agent.domain.source_governance.policies import SourceFieldAuthorityPolicy
from opportunity_agent.domain.validation.value_objects.validation_profile_status import (
    OpportunityValidationProfileStatus,
)


class PersistOpportunityValidationAssessment:
    """Append assessments only when canonical and source-version provenance is exact.

    Source authority is read from the current versioned governance registry. An approved
    acquisition permission, connector ID, or hostname is never converted into authority.
    """

    def __init__(
        self,
        *,
        catalog_unit_of_work: CatalogUnitOfWork,
        source_assertion_unit_of_work: SourceAssertionUnitOfWork,
    ) -> None:
        self._catalog_unit_of_work = catalog_unit_of_work
        self._source_assertion_unit_of_work = source_assertion_unit_of_work

    async def execute(
        self,
        command: PersistOpportunityValidationAssessmentCommand,
    ) -> PersistOpportunityValidationAssessmentResult:
        """Check exact canonical links and evidence IDs before appending the snapshot."""
        assessment = command.assessment
        profile_id = assessment.validation_profile_id
        profile_revision = assessment.validation_profile_revision
        profile_context_key = assessment.validation_profile_context_key
        if profile_id is None or profile_revision is None or profile_context_key is None:
            raise InvariantViolation(
                "VALIDATION_ASSESSMENT_PROFILE_REFERENCE_REQUIRED",
                "A persisted assessment must reference an exact approved profile revision.",
            )
        async with self._catalog_unit_of_work as transaction:
            opportunity = await transaction.opportunities.get_version(
                assessment.opportunity_id,
                assessment.opportunity_version,
            )
            if opportunity is None:
                raise ApplicationResourceNotFound(
                    "Canonical opportunity version",
                    f"{assessment.opportunity_id}@{assessment.opportunity_version}",
                )
            linked_source_ids = opportunity.source_item_ids
            if opportunity.category.strip().casefold() != assessment.rule_set_category:
                raise InvariantViolation(
                    "VALIDATION_RULE_SET_CATEGORY_MISMATCH",
                    "The validation rule set category must match the canonical opportunity "
                    "category.",
                )
            required_source_ids = frozenset(
                source_id for field in assessment.fields for source_id in field.source_item_ids
            )
            if not required_source_ids.issubset(linked_source_ids):
                raise InvariantViolation(
                    "VALIDATION_EVIDENCE_SOURCE_NOT_LINKED",
                    "Assessment evidence references a source item not linked to the "
                    "assessed canonical opportunity version.",
                )

            source_versions: dict[EntityId, int] = {}
            source_provider_ids: dict[EntityId, EntityId] = {}
            for source_item_id in sorted(required_source_ids, key=str):
                source_version = await transaction.opportunities.get_linked_source_item_version(
                    assessment.opportunity_id,
                    source_item_id,
                    opportunity_version=assessment.opportunity_version,
                )
                if source_version is None:
                    raise InvariantViolation(
                        "VALIDATION_EVIDENCE_SOURCE_VERSION_MISSING",
                        "A linked source item has no version in the assessed canonical snapshot.",
                    )
                source_versions[source_item_id] = source_version

                source_item = await transaction.source_items.get_version(
                    source_item_id,
                    source_version,
                )
                if source_item is None:
                    raise InvariantViolation(
                        "VALIDATION_EVIDENCE_SOURCE_VERSION_NOT_FOUND",
                        "A canonical source link references a source-item version that cannot "
                        "be loaded.",
                    )
                source_provider_ids[source_item_id] = source_item.identity.source_id

        assertion_ids = tuple(
            assertion_id for field in assessment.fields for assertion_id in field.assertion_ids
        )
        if len(set(assertion_ids)) != len(assertion_ids):
            raise InvariantViolation(
                "VALIDATION_ASSESSMENT_REPEATED_ASSERTION",
                "An extracted assertion cannot be referenced by multiple validation fields.",
            )

        if assertion_ids:
            async with self._source_assertion_unit_of_work as transaction:
                assertions = await transaction.source_assertions.list_assertions_by_ids(
                    assertion_ids
                )
        else:
            assertions = ()

        assertions_by_id = {item.assertion_id: item for item in assertions}
        if set(assertions_by_id) != set(assertion_ids):
            raise InvariantViolation(
                "VALIDATION_ASSESSMENT_ASSERTION_NOT_FOUND",
                "Every assertion reference must resolve to persisted source evidence.",
            )

        for field in assessment.fields:
            field_assertions = tuple(
                assertions_by_id[identifier] for identifier in field.assertion_ids
            )
            expected_sources = frozenset(assertion.source_item_id for assertion in field_assertions)
            expected_evidence = frozenset(
                evidence.evidence_id
                for assertion in field_assertions
                for evidence in assertion.evidence
            )
            if expected_sources != frozenset(field.source_item_ids):
                raise InvariantViolation(
                    "VALIDATION_ASSESSMENT_SOURCE_REFERENCE_MISMATCH",
                    "Field source-item references do not match its extracted assertions.",
                )
            if expected_evidence != frozenset(field.evidence_ids):
                raise InvariantViolation(
                    "VALIDATION_ASSESSMENT_EVIDENCE_REFERENCE_MISMATCH",
                    "Field evidence references do not match its extracted assertions.",
                )
            if any(assertion.field_path != field.field_path for assertion in field_assertions):
                raise InvariantViolation(
                    "VALIDATION_ASSESSMENT_FIELD_PATH_MISMATCH",
                    "A field assessment references an assertion for a different field path.",
                )
            if any(
                source_versions.get(assertion.source_item_id) != assertion.source_item_version
                for assertion in field_assertions
            ):
                raise InvariantViolation(
                    "VALIDATION_ASSESSMENT_SOURCE_VERSION_MISMATCH",
                    "An assertion does not belong to the source-item version captured by "
                    "the canonical opportunity snapshot.",
                )
        async with self._catalog_unit_of_work as transaction:
            profile = await transaction.opportunity_validation_profiles.get_approved_version(
                profile_id,
                profile_revision,
                at=assessment.evaluated_at,
                for_update=True,
            )
            if profile is None or profile.status is not OpportunityValidationProfileStatus.APPROVED:
                raise InvariantViolation(
                    "VALIDATION_ASSESSMENT_PROFILE_NOT_APPROVED_AT_TIME",
                    "The referenced validation profile revision was not approved and effective "
                    "at the assessment timestamp.",
                )
            if (
                profile.context_key != profile_context_key
                or profile.rule_set.category != assessment.rule_set_category
                or profile.rule_set.version != assessment.rule_set_version
            ):
                raise InvariantViolation(
                    "VALIDATION_ASSESSMENT_PROFILE_IDENTITY_MISMATCH",
                    "The assessment category, version, or context does not match its approved "
                    "validation profile revision.",
                )
            fields_by_path = {field.field_path: field for field in assessment.fields}
            if not set(profile.rule_set.required_fields).issubset(fields_by_path):
                raise InvariantViolation(
                    "VALIDATION_ASSESSMENT_PROFILE_REQUIRED_FIELDS_MISSING",
                    "The assessment does not include every required field in its approved "
                    "validation profile.",
                )
            for field in assessment.fields:
                expected_required = field.field_path in profile.rule_set.required_fields
                expected_critical = field.field_path in profile.rule_set.critical_fields
                if (
                    field.required is not expected_required
                    or field.critical is not expected_critical
                ):
                    raise InvariantViolation(
                        "VALIDATION_ASSESSMENT_PROFILE_FIELD_POLICY_MISMATCH",
                        "Field requirement flags must exactly match the approved profile revision.",
                    )
            authority_by_provider: dict[EntityId, SourceAuthorization | None] = {}
            for field in assessment.fields:
                explicit_source_ids = frozenset(
                    assertion.source_item_id
                    for assertion in assertions_by_id.values()
                    if assertion.field_path == field.field_path
                    and assertion.status is AssertionStatus.EXPLICIT
                )
                actual_authority: set[EntityId] = set()
                for source_item_id in explicit_source_ids:
                    source_provider_id = source_provider_ids.get(source_item_id)
                    if source_provider_id is None:
                        continue
                    if source_provider_id not in authority_by_provider:
                        authority_revision = await transaction.source_authorizations.get_current(
                            source_provider_id,
                            for_update=True,
                        )
                        authority_by_provider[source_provider_id] = (
                            authority_revision.authorization
                            if authority_revision is not None
                            else None
                        )
                    authorization = authority_by_provider[source_provider_id]
                    if SourceFieldAuthorityPolicy.allows(
                        authorization,
                        category=assessment.rule_set_category,
                        field_path=field.field_path,
                        at=assessment.evaluated_at,
                    ):
                        actual_authority.add(source_item_id)
                expected_authoritative_flag = bool(actual_authority)
                if field.has_authoritative_explicit_evidence != expected_authoritative_flag:
                    raise InvariantViolation(
                        "VALIDATION_ASSESSMENT_AUTHORITY_FLAG_MISMATCH",
                        "The authoritative evidence flag must match the current source-governance "
                        "declaration for an explicit assertion from this exact source, category, "
                        "and field.",
                    )

            await transaction.opportunity_validation_assessments.add(assessment)
            await transaction.commit()

        return PersistOpportunityValidationAssessmentResult(
            assessment=assessment,
            persisted=True,
        )
