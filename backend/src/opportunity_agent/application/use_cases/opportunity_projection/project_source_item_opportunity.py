"""Project only explicit, source-versioned assertions into canonical opportunities."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import cast

from opportunity_agent.application.contracts.commands.project_source_item_opportunity import (
    ProjectSourceItemOpportunityCommand,
)
from opportunity_agent.application.contracts.results import (
    OpportunityProjectionOutcome,
    ProjectSourceItemOpportunityResult,
)
from opportunity_agent.application.ports.transactions.catalog_unit_of_work import (
    CatalogUnitOfWork,
)
from opportunity_agent.application.ports.transactions.source_assertion_unit_of_work import (
    SourceAssertionUnitOfWork,
)
from opportunity_agent.domain.assertions import AssertionStatus, FieldAssertionAssessment
from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    AssertionValue,
    ExtractedAssertion,
)
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.policies.opportunity_relevance_policy import (
    OpportunityRelevancePolicy,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_classification import (
    ClassificationEvidence,
    OpportunityClassification,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject, InvariantViolation
from opportunity_agent.domain.shared.identifiers import EntityId
from opportunity_agent.domain.source_items.entities.source_item import SourceItem

_JOBICY_CONNECTOR_ID = "jobicy-public-jobs-api-v1"
_HIMALAYAS_CONNECTOR_ID = "himalayas-remote-jobs-public-api-v1"
_EDX_CONNECTOR_ID = "edx-course-catalog-api-v1"
_SUPPORTED_CONNECTOR_IDS = frozenset(
    {
        "grants-gov-api-v1",
        "grants-watch-funding-api-v2",
        "the-stack-public-jobs-api-v1",
        "world-bank-procurement-notice-api-v1",
        "ted-public-notices-search-api-v3",
        "rss-atom-feed-v1",
        "eu-funding-tenders-api-v1",
        _JOBICY_CONNECTOR_ID,
        _HIMALAYAS_CONNECTOR_ID,
        _EDX_CONNECTOR_ID,
        "leboursier-catalogue-web-v1",
        "opportunities-for-africans-rss-v1",
        "jubajobs-jobs-rss-v1",
        "jubajobs-tenders-rss-v1",
        "jubajobs-opportunities-rss-v1",
    }
)
_RSS_CONNECTOR_IDS = frozenset(
    {
        "rss-atom-feed-v1",
        "opportunities-for-africans-rss-v1",
        "jubajobs-jobs-rss-v1",
        "jubajobs-tenders-rss-v1",
        "jubajobs-opportunities-rss-v1",
    }
)
_CLASSIFICATION_INPUT_FIELDS = (
    "opportunity.title",
    "opportunity.category",
    "eligibility.applicant_types",
    "eligibility.description",
    "funding.instruments",
    "funding.categories",
    "funding.cost_sharing",
    "funding.award_floor",
    "funding.award_ceiling",
)
_POLICY_EVIDENCE_FIELDS: Mapping[str, tuple[str, ...]] = {
    "title": ("opportunity.title",),
    "source_category": ("opportunity.category",),
    "applicant_types": ("eligibility.applicant_types",),
    "eligibility_text": ("eligibility.description",),
    "cost_sharing": ("funding.cost_sharing",),
    "award_floor/award_ceiling": (
        "funding.award_floor",
        "funding.award_ceiling",
    ),
}
_EXPECTED_TYPES: Mapping[str, type[object]] = {
    "opportunity.title": str,
    "opportunity.category": str,
    "opportunity.description": str,
    "opportunity.organizer": str,
    "opportunity.study_level": str,
    "application.deadline": date,
    "application.url": str,
    "eligibility.applicant_types": tuple,
    "eligibility.description": str,
    "funding.instruments": tuple,
    "funding.categories": tuple,
    "funding.cost_sharing": bool,
    "funding.award_floor": str,
    "funding.award_ceiling": str,
}


def _explicit_assertions(
    assessments: tuple[FieldAssertionAssessment, ...],
) -> dict[str, tuple[ExtractedAssertion, ...]]:
    """Index only claims whose field and individual assertions are explicitly stated."""
    result: dict[str, tuple[ExtractedAssertion, ...]] = {}
    for assessment in assessments:
        if assessment.status is not AssertionStatus.EXPLICIT:
            continue
        assertions = tuple(
            assertion
            for assertion in assessment.assertions
            if assertion.status is AssertionStatus.EXPLICIT
        )
        if not assertions:
            continue
        expected_type = _EXPECTED_TYPES.get(assessment.field_path)
        if expected_type is not None and any(
            type(assertion.value) is not expected_type for assertion in assertions
        ):
            raise InvariantViolation(
                "SOURCE_ASSERTION_VALUE_TYPE_MISMATCH",
                f"Explicit field {assessment.field_path} has an unexpected value type.",
            )
        result[assessment.field_path] = assertions
    return result


def _value_for(
    assertions_by_path: Mapping[str, tuple[ExtractedAssertion, ...]],
    field_path: str,
) -> AssertionValue | None:
    assertions = assertions_by_path.get(field_path, ())
    return assertions[0].value if assertions else None


def _metadata_from_assertions(
    assertions_by_path: Mapping[str, tuple[ExtractedAssertion, ...]],
) -> dict[str, object]:
    """Translate the extractor's dotted paths to the relevance policy's field names."""
    path_to_policy_key = {
        "opportunity.category": "source_category",
        "eligibility.applicant_types": "applicant_types",
        "eligibility.description": "eligibility_text",
        "funding.instruments": "funding_instruments",
        "funding.categories": "funding_categories",
        "funding.cost_sharing": "cost_sharing",
        "funding.award_floor": "award_floor",
        "funding.award_ceiling": "award_ceiling",
    }
    metadata: dict[str, object] = {}
    for path, key in path_to_policy_key.items():
        value = _value_for(assertions_by_path, path)
        if value is not None:
            metadata[key] = value
    return metadata


def _classification_metadata(
    source_item: SourceItem,
    assertions_by_path: Mapping[str, tuple[ExtractedAssertion, ...]],
) -> dict[str, object]:
    """Build classifier inputs from explicit claims plus trusted connector identity.

    Provider collections are fixed by the registered connector identity. They are
    governance-backed routing facts, not guesses from a title or an employer excerpt.
    """
    connector_id = source_item.provenance.connector_id
    metadata = _metadata_from_assertions(assertions_by_path)
    if connector_id in {
        _JOBICY_CONNECTOR_ID,
        _HIMALAYAS_CONNECTOR_ID,
        "the-stack-public-jobs-api-v1",
    }:
        metadata["collection"] = "remote_jobs"
    elif connector_id == _EDX_CONNECTOR_ID:
        metadata["collection"] = "learning_courses"
    elif connector_id == "jubajobs-jobs-rss-v1":
        metadata["collection"] = "jobs"
    elif connector_id in {
        "jubajobs-tenders-rss-v1",
        "world-bank-procurement-notice-api-v1",
        "ted-public-notices-search-api-v3",
    }:
        metadata["collection"] = "tenders"
    elif connector_id == "grants-watch-funding-api-v2":
        metadata["collection"] = "funding_calls"
    return metadata


def _references_for_paths(
    source_item: SourceItem,
    assertions_by_path: Mapping[str, tuple[ExtractedAssertion, ...]],
    field_paths: tuple[str, ...],
) -> tuple[tuple[EntityId, ...], tuple[EntityId, ...]]:
    assertions: list[ExtractedAssertion] = []
    seen_assertions: set[EntityId] = set()
    for path in field_paths:
        for assertion in assertions_by_path.get(path, ()):
            if assertion.assertion_id not in seen_assertions:
                assertions.append(assertion)
                seen_assertions.add(assertion.assertion_id)
    if not assertions:
        raise InvariantViolation(
            "CLASSIFICATION_EVIDENCE_WITHOUT_EXPLICIT_ASSERTION",
            "A classification explanation must resolve to an explicit source assertion.",
        )
    assertion_ids = tuple(assertion.assertion_id for assertion in assertions)
    evidence_ids = tuple(
        dict.fromkeys(
            evidence.evidence_id
            for assertion in assertions
            for evidence in assertion.evidence
            if evidence.source_item_id == source_item.source_item_id
            and evidence.source_item_version == source_item.version
        )
    )
    if not evidence_ids:
        raise InvariantViolation(
            "CLASSIFICATION_EVIDENCE_WITHOUT_SOURCE_PROOF",
            "An explicit classification assertion must retain its source evidence.",
        )
    return assertion_ids, evidence_ids


def _classification_with_source_references(
    source_item: SourceItem,
    classification: OpportunityClassification,
    assertions_by_path: Mapping[str, tuple[ExtractedAssertion, ...]],
) -> OpportunityClassification:
    """Bind every policy explanation and classification input to exact proof IDs."""
    enriched: list[ClassificationEvidence] = []
    represented_paths: set[str] = set()
    for explanation in classification.evidence:
        if explanation.field == "collection":
            # This is a trusted connector-policy decision, not a claim from the
            # employer or job listing. Its provenance is the registered connector ID.
            enriched.append(
                ClassificationEvidence(
                    field=explanation.field,
                    explanation=explanation.explanation,
                )
            )
            continue
        field_paths = _POLICY_EVIDENCE_FIELDS.get(explanation.field)
        if field_paths is None:
            raise InvariantViolation(
                "UNMAPPED_CLASSIFICATION_EVIDENCE_FIELD",
                f"No source assertion mapping exists for classifier field {explanation.field}.",
            )
        assertion_ids, evidence_ids = _references_for_paths(
            source_item,
            assertions_by_path,
            field_paths,
        )
        represented_paths.update(field_paths)
        enriched.append(
            ClassificationEvidence(
                field=explanation.field,
                explanation=explanation.explanation,
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                assertion_ids=assertion_ids,
                evidence_ids=evidence_ids,
            )
        )

    # Preserve exact provenance for policy inputs which determine classification
    # but are not currently emitted as narrative explanations by the policy.
    for field_path in _CLASSIFICATION_INPUT_FIELDS:
        if field_path in represented_paths or not assertions_by_path.get(field_path):
            continue
        assertion_ids, evidence_ids = _references_for_paths(
            source_item,
            assertions_by_path,
            (field_path,),
        )
        enriched.append(
            ClassificationEvidence(
                field=field_path,
                explanation=(
                    f"Champ source explicite utilisé par le classifieur "
                    f"{classification.classifier_version}."
                ),
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                assertion_ids=assertion_ids,
                evidence_ids=evidence_ids,
            )
        )

    return OpportunityClassification(
        classifier_version=classification.classifier_version,
        opportunity_type=classification.opportunity_type,
        target_audience=classification.target_audience,
        audience_segments=classification.audience_segments,
        student_relevance=classification.student_relevance,
        student_relevance_score=classification.student_relevance_score,
        international_individual_eligibility=classification.international_individual_eligibility,
        international_organization_eligibility=classification.international_organization_eligibility,
        foreign_components_allowed=classification.foreign_components_allowed,
        funding_coverage=classification.funding_coverage,
        confidence=classification.confidence,
        evidence=tuple(enriched),
    )


class ProjectSourceItemOpportunity:
    """Turn a persisted source assertion batch into one versioned canonical candidate."""

    def __init__(
        self,
        source_assertion_unit_of_work: SourceAssertionUnitOfWork,
        catalog_unit_of_work: CatalogUnitOfWork,
        *,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
    ) -> None:
        self._source_assertion_unit_of_work = source_assertion_unit_of_work
        self._catalog_unit_of_work = catalog_unit_of_work
        self._analyzer_version = analyzer_version
        self._prompt_version = prompt_version
        self._schema_version = schema_version
        if any(not item.strip() for item in (analyzer_version, prompt_version, schema_version)):
            raise InvalidValueObject("Projection assertion-batch versions must not be blank.")

    async def classify_candidate_category(self, source_item: SourceItem) -> str:
        """Return the exact projector classifier result for validation-profile routing.

        This is only a routing signal. It does not assert that any field is verified or
        that the opportunity is eligible for canonical projection.
        """
        if source_item.provenance.connector_id not in _SUPPORTED_CONNECTOR_IDS:
            raise InvalidValueObject(
                "Opportunity classification requires a supported source-item connector."
            )

        async with self._source_assertion_unit_of_work as transaction:
            assessments = await transaction.source_assertions.list_assessments(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                analyzer_version=self._analyzer_version,
                prompt_version=self._prompt_version,
                schema_version=self._schema_version,
            )

        if not assessments:
            raise InvariantViolation(
                "SOURCE_ITEM_CLASSIFICATION_ASSERTION_BATCH_REQUIRED",
                "The exact Source Item extraction batch must exist before classification.",
            )

        assertions_by_path = _explicit_assertions(assessments)
        title_value = _value_for(assertions_by_path, "opportunity.title")
        if type(title_value) is not str:
            return "UNCLASSIFIED"

        classification = OpportunityRelevancePolicy.classify(
            title=title_value,
            metadata=_classification_metadata(source_item, assertions_by_path),
        )
        return classification.opportunity_type

    async def execute(
        self,
        command: ProjectSourceItemOpportunityCommand,
    ) -> ProjectSourceItemOpportunityResult:
        source_item = command.source_item
        if source_item.provenance.connector_id not in _SUPPORTED_CONNECTOR_IDS:
            raise InvalidValueObject(
                "Opportunity projection requires a supported source-item connector."
            )
        at = command.projected_at or datetime.now(UTC)
        if at.tzinfo is None or at.utcoffset() is None:
            raise InvalidValueObject("Opportunity projection timestamp must be timezone-aware.")

        async with self._source_assertion_unit_of_work as assertions_transaction:
            assessments = await assertions_transaction.source_assertions.list_assessments(
                source_item_id=source_item.source_item_id,
                source_item_version=source_item.version,
                analyzer_version=self._analyzer_version,
                prompt_version=self._prompt_version,
                schema_version=self._schema_version,
            )

        if not assessments:
            return ProjectSourceItemOpportunityResult(
                outcome=OpportunityProjectionOutcome.INSUFFICIENT_EXPLICIT_DATA,
                reason="assertion_batch_not_found",
            )

        assertions_by_path = _explicit_assertions(assessments)
        title_value = _value_for(assertions_by_path, "opportunity.title")
        if type(title_value) is not str:
            return ProjectSourceItemOpportunityResult(
                outcome=OpportunityProjectionOutcome.INSUFFICIENT_EXPLICIT_DATA,
                reason="explicit_title_required",
            )
        organizer_value = _value_for(assertions_by_path, "opportunity.organizer")
        organizer = cast(str | None, organizer_value)
        description_value = _value_for(assertions_by_path, "opportunity.description")
        description = cast(str | None, description_value)
        application_deadline = cast(
            date | None,
            _value_for(assertions_by_path, "application.deadline"),
        )
        application_url = cast(
            str | None,
            _value_for(assertions_by_path, "application.url"),
        )
        metadata = _classification_metadata(source_item, assertions_by_path)
        classification = OpportunityRelevancePolicy.classify(
            title=title_value,
            metadata=metadata,
        )
        if (
            source_item.provenance.connector_id in _RSS_CONNECTOR_IDS
            and classification.opportunity_type == "UNCLASSIFIED"
        ):
            return ProjectSourceItemOpportunityResult(
                outcome=OpportunityProjectionOutcome.INSUFFICIENT_EXPLICIT_DATA,
                reason="rss_title_does_not_identify_an_opportunity_type",
            )
        classification = _classification_with_source_references(
            source_item,
            classification,
            assertions_by_path,
        )

        async with self._catalog_unit_of_work as catalog_transaction:
            current_source_item = await catalog_transaction.source_items.get_current(
                source_item.source_item_id
            )
            if current_source_item is None:
                raise InvariantViolation(
                    "PROJECTED_SOURCE_ITEM_NOT_PERSISTED",
                    "Only an ingested source publication can be projected canonically.",
                )
            if (
                current_source_item.version != source_item.version
                or current_source_item.content_fingerprint != source_item.content_fingerprint
            ):
                return ProjectSourceItemOpportunityResult(
                    outcome=OpportunityProjectionOutcome.STALE_SOURCE_VERSION,
                    reason="source_item_version_is_no_longer_current",
                )

            matches = await catalog_transaction.opportunities.list_current_for_source_item(
                source_item.source_item_id
            )
            if len(matches) > 1:
                return ProjectSourceItemOpportunityResult(
                    outcome=OpportunityProjectionOutcome.AMBIGUOUS,
                    candidates=matches,
                    reason="source_item_is_linked_to_multiple_canonical_opportunities",
                )

            if not matches:
                opportunity = CanonicalOpportunity.create(
                    title=title_value,
                    category=classification.opportunity_type,
                    source_item_ids=frozenset({source_item.source_item_id}),
                    at=at,
                    organizer=organizer,
                    description=description,
                    application_deadline=application_deadline,
                    application_url=application_url,
                    classification=classification,
                )
                await catalog_transaction.opportunities.add_initial(opportunity)
                await catalog_transaction.commit()
                return ProjectSourceItemOpportunityResult(
                    outcome=OpportunityProjectionOutcome.CREATED,
                    opportunity=opportunity,
                )

            current = matches[0]
            linked_source_version = (
                await catalog_transaction.opportunities.get_linked_source_item_version(
                    current.opportunity_id,
                    source_item.source_item_id,
                )
            )
            if linked_source_version is None:
                raise InvariantViolation(
                    "CANONICAL_SOURCE_VERSION_LINK_MISSING",
                    "A matched canonical opportunity must retain its current source version.",
                )
            if linked_source_version > source_item.version:
                return ProjectSourceItemOpportunityResult(
                    outcome=OpportunityProjectionOutcome.STALE_SOURCE_VERSION,
                    opportunity=current,
                    reason="canonical_snapshot_already_contains_a_newer_source_version",
                )

            revised = current.revise_details(
                title=title_value,
                category=classification.opportunity_type,
                organizer=organizer if organizer is not None else current.organizer,
                description=description if description is not None else current.description,
                at=at,
                classification=classification,
                application_deadline=application_deadline,
                application_url=application_url,
            )
            changed_details = revised is not current
            if not changed_details and linked_source_version == source_item.version:
                return ProjectSourceItemOpportunityResult(
                    outcome=OpportunityProjectionOutcome.UNCHANGED,
                    opportunity=current,
                )
            if not changed_details:
                revised = current.refresh_source_item_revision(
                    source_item.source_item_id,
                    at=at,
                )
            await catalog_transaction.opportunities.add_revision(
                revised,
                expected_previous_version=current.version.value,
            )
            await catalog_transaction.commit()
            return ProjectSourceItemOpportunityResult(
                outcome=OpportunityProjectionOutcome.UPDATED,
                opportunity=revised,
            )
