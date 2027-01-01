"""Tests for safe projection from persisted Grants.gov assertions."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import TracebackType
from unittest.mock import AsyncMock

import pytest

from opportunity_agent.application.contracts.commands.project_source_item_opportunity import (
    ProjectSourceItemOpportunityCommand,
)
from opportunity_agent.application.contracts.results import (
    OpportunityProjectionOutcome,
)
from opportunity_agent.application.use_cases.opportunity_projection import (
    ProjectSourceItemOpportunity,
)
from opportunity_agent.domain.assertions import (
    AssertionStatus,
    Evidence,
    EvidenceLocator,
    EvidenceLocatorKind,
    ExtractedAssertion,
    FieldAssertionAssessment,
)
from opportunity_agent.domain.opportunities.entities.canonical_opportunity import (
    CanonicalOpportunity,
)
from opportunity_agent.domain.opportunities.value_objects.opportunity_version import (
    OpportunityVersion,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.identifiers import EntityId, new_entity_id
from opportunity_agent.domain.source_items.entities.source_item import SourceItem
from opportunity_agent.domain.source_items.value_objects.source_identity import SourceIdentity
from opportunity_agent.domain.source_items.value_objects.source_provenance import SourceProvenance
from opportunity_agent.integrations.himalayas_metadata_extractor import HimalayasMetadataExtractor
from opportunity_agent.integrations.jobicy_metadata_extractor import JobicyMetadataExtractor

NOW = datetime(2026, 12, 23, 10, 0, tzinfo=UTC)
ANALYZER_VERSION = "grants-gov-structured-metadata-v1"
PROMPT_VERSION = "not_applicable_deterministic_extractor"
SCHEMA_VERSION = "grants-gov-assertions-v1"


def make_source_item(
    *,
    version: int = 1,
    connector_id: str = "grants-gov-api-v1",
    title: str = "Scholarship for African Students",
) -> SourceItem:
    source_id = new_entity_id()
    source_url = {
        "rss-atom-feed-v1": "https://feed.example/opportunities/projection-test",
        "jobicy-public-jobs-api-v1": "https://jobicy.com/jobs/173747-software-engineer",
        "himalayas-remote-jobs-public-api-v1": (
            "https://himalayas.app/companies/example-co/jobs/projection-test"
        ),
        "edx-course-catalog-api-v1": (
            "https://www.edx.org/learn/computer-science/harvard-university-cs50"
        ),
        "eu-funding-tenders-api-v1": (
            "https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/"
            "opportunities/topic-details/HORIZON-CL4-2027-01-01"
        ),
    }.get(connector_id, "https://www.grants.gov/search-results-detail/projection-test")
    provenance = SourceProvenance(
        source_id=source_id,
        connector_id=connector_id,
        original_url=source_url,
        retrieved_at=NOW + timedelta(minutes=version - 1),
    )
    return SourceItem(
        source_item_id=new_entity_id(),
        identity=SourceIdentity(
            source_id=source_id,
            external_item_id="projection-test",
            canonical_url=source_url,
        ),
        provenance=provenance,
        content_fingerprint=str(version) * 64,
        retrieved_at=provenance.retrieved_at,
        version=version,
        title=title,
        snippet="{}",
        content_type=(
            "application/rss+xml" if connector_id == "rss-atom-feed-v1" else "application/json"
        ),
    )


def make_source_item_version(previous: SourceItem, *, version: int) -> SourceItem:
    provenance = SourceProvenance(
        source_id=previous.identity.source_id,
        connector_id=previous.provenance.connector_id,
        original_url=previous.provenance.original_url,
        retrieved_at=NOW + timedelta(minutes=version - 1),
    )
    return SourceItem(
        source_item_id=previous.source_item_id,
        identity=previous.identity,
        provenance=provenance,
        content_fingerprint=str(version) * 64,
        retrieved_at=provenance.retrieved_at,
        version=version,
        title=previous.title,
        snippet=previous.snippet,
        content_type=previous.content_type,
    )


def make_assertion(
    source_item: SourceItem,
    field_path: str,
    value: object,
    *,
    status: AssertionStatus = AssertionStatus.EXPLICIT,
) -> ExtractedAssertion:
    observed = str(value)
    evidence = Evidence.capture(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        locator=EvidenceLocator(
            kind=(
                EvidenceLocatorKind.STRUCTURED_FIELD
                if field_path == "opportunity.title"
                else EvidenceLocatorKind.JSON_POINTER
            ),
            locator=(
                field_path
                if field_path == "opportunity.title"
                else "/" + field_path.replace(".", "/")
            ),
        ),
        observed_value=observed,
        at=NOW,
    )
    return ExtractedAssertion.create(
        source_item_id=source_item.source_item_id,
        source_item_version=source_item.version,
        field_path=field_path,
        value=value,  # type: ignore[arg-type]
        status=status,
        evidence=(evidence,),
        confidence=Decimal("1"),
        analyzer_version=ANALYZER_VERSION,
        prompt_version=PROMPT_VERSION,
        schema_version=SCHEMA_VERSION,
        extracted_at=NOW,
        inference_rule="unit-test-rule" if status is AssertionStatus.INFERRED else None,
    )


def make_assessments(source_item: SourceItem) -> tuple[FieldAssertionAssessment, ...]:
    values = (
        ("opportunity.title", source_item.title),
        ("opportunity.description", "Support for African graduate students."),
        ("application.deadline", date(2027, 1, 31)),
        ("application.url", "https://apply.example.org/scholarship"),
        ("opportunity.organizer", "Example Agency"),
        ("eligibility.applicant_types", ("Individuals",)),
        (
            "eligibility.description",
            "International applicants are eligible to apply.",
        ),
        ("funding.instruments", ("Grant",)),
        ("funding.categories", ("Education",)),
        ("funding.cost_sharing", False),
        ("funding.award_floor", "$500"),
    )
    assessments = []
    for field_path, value in values:
        assertion = make_assertion(source_item, field_path, value)
        assessments.append(
            FieldAssertionAssessment(
                field_path=field_path,
                status=AssertionStatus.EXPLICIT,
                assertions=(assertion,),
            )
        )
    return tuple(assessments)


class FakeSourceAssertionRepository:
    def __init__(self, assessments: tuple[FieldAssertionAssessment, ...]) -> None:
        self.assessments = assessments
        self.request: dict[str, object] | None = None

    async def list_assessments(
        self,
        *,
        source_item_id: EntityId,
        source_item_version: int,
        analyzer_version: str,
        prompt_version: str,
        schema_version: str,
    ) -> tuple[FieldAssertionAssessment, ...]:
        self.request = {
            "source_item_id": source_item_id,
            "source_item_version": source_item_version,
            "analyzer_version": analyzer_version,
            "prompt_version": prompt_version,
            "schema_version": schema_version,
        }
        return self.assessments


class FakeSourceAssertionUnitOfWork:
    def __init__(self, assessments: tuple[FieldAssertionAssessment, ...]) -> None:
        self.source_assertions = FakeSourceAssertionRepository(assessments)
        self.entered = False

    async def __aenter__(self) -> FakeSourceAssertionUnitOfWork:
        self.entered = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None


class FakeSourceItemRepository:
    def __init__(self, current: SourceItem | None) -> None:
        self.current = current

    async def get_current(self, source_item_id: EntityId) -> SourceItem | None:
        return self.current


class FakeOpportunityRepository:
    def __init__(
        self,
        matches: tuple[CanonicalOpportunity, ...] = (),
        *,
        linked_source_version: int | None = None,
    ) -> None:
        self.matches = matches
        self.linked_source_version = linked_source_version
        self.add_initial = AsyncMock()
        self.add_revision = AsyncMock()
        self.list_current_for_source_item = AsyncMock(return_value=matches)
        self.get_linked_source_item_version = AsyncMock(return_value=linked_source_version)


class FakeCatalogUnitOfWork:
    def __init__(
        self,
        source_item: SourceItem | None,
        opportunities: FakeOpportunityRepository,
    ) -> None:
        self.source_items = FakeSourceItemRepository(source_item)
        self.opportunities = opportunities
        self.commit = AsyncMock()
        self.entered = False

    async def __aenter__(self) -> FakeCatalogUnitOfWork:
        self.entered = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None


def make_projector(
    source_item: SourceItem,
    assessments: tuple[FieldAssertionAssessment, ...] | None = None,
    *,
    matches: tuple[CanonicalOpportunity, ...] = (),
    linked_source_version: int | None = None,
    current_source_item: SourceItem | None = None,
) -> tuple[ProjectSourceItemOpportunity, FakeSourceAssertionUnitOfWork, FakeCatalogUnitOfWork]:
    assertions_uow = FakeSourceAssertionUnitOfWork(
        make_assessments(source_item) if assessments is None else assessments
    )
    opportunity_repository = FakeOpportunityRepository(
        matches,
        linked_source_version=linked_source_version,
    )
    catalog_uow = FakeCatalogUnitOfWork(
        source_item if current_source_item is None else current_source_item,
        opportunity_repository,
    )
    projector = ProjectSourceItemOpportunity(
        assertions_uow,
        catalog_uow,
        analyzer_version=ANALYZER_VERSION,
        prompt_version=PROMPT_VERSION,
        schema_version=SCHEMA_VERSION,
    )
    return projector, assertions_uow, catalog_uow


@pytest.mark.asyncio
async def test_creates_canonical_candidate_from_explicit_assertions_with_exact_proof_ids() -> None:
    source_item = make_source_item()
    projector, assertions_uow, catalog_uow = make_projector(source_item)

    result = await projector.execute(
        ProjectSourceItemOpportunityCommand(source_item=source_item, projected_at=NOW)
    )

    assert result.outcome is OpportunityProjectionOutcome.CREATED
    assert result.opportunity is not None
    assert result.opportunity.status.value == "CANDIDATE"
    assert result.opportunity.title == "Scholarship for African Students"
    assert result.opportunity.category == "SCHOLARSHIP"
    assert result.opportunity.organizer == "Example Agency"
    assert result.opportunity.description == "Support for African graduate students."
    assert result.opportunity.application_deadline == date(2027, 1, 31)
    assert result.opportunity.application_url == "https://apply.example.org/scholarship"
    assert result.opportunity.source_item_ids == frozenset({source_item.source_item_id})
    assert result.opportunity.classification is not None
    references = result.opportunity.classification.evidence
    assert references
    assert all(item.source_item_id == source_item.source_item_id for item in references)
    assert all(item.source_item_version == source_item.version for item in references)
    assert all(item.assertion_ids and item.evidence_ids for item in references)
    assert any(item.field == "funding.categories" for item in references)
    assert any(item.field == "funding.instruments" for item in references)
    assert assertions_uow.source_assertions.request == {
        "source_item_id": source_item.source_item_id,
        "source_item_version": source_item.version,
        "analyzer_version": ANALYZER_VERSION,
        "prompt_version": PROMPT_VERSION,
        "schema_version": SCHEMA_VERSION,
    }
    catalog_uow.opportunities.add_initial.assert_awaited_once_with(result.opportunity)
    catalog_uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_does_not_use_inferred_or_conflicting_values_for_classification() -> None:
    source_item = make_source_item()
    baseline = make_assessments(source_item)
    title = baseline[0]
    conflicting = FieldAssertionAssessment(
        field_path="eligibility.description",
        status=AssertionStatus.CONFLICTING,
        assertions=(
            make_assertion(
                source_item,
                "eligibility.description",
                "International applicants are eligible.",
            ),
            make_assertion(
                source_item,
                "eligibility.description",
                "Only US applicants are eligible.",
            ),
        ),
    )
    assessments = (title, conflicting)
    projector, _, catalog_uow = make_projector(source_item, assessments)

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.CREATED
    assert result.opportunity is not None
    assert result.opportunity.classification is not None
    assert result.opportunity.classification.international_individual_eligibility == "NOT_STATED"
    assert all(
        item.field != "eligibility_text" for item in result.opportunity.classification.evidence
    )
    catalog_uow.opportunities.add_initial.assert_awaited_once()


@pytest.mark.asyncio
async def test_missing_explicit_title_does_not_create_a_canonical_opportunity() -> None:
    source_item = make_source_item()
    assessment = FieldAssertionAssessment(
        field_path="opportunity.title",
        status=AssertionStatus.MISSING,
        reason="source_title_unavailable",
    )
    projector, _, catalog_uow = make_projector(source_item, (assessment,))

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.INSUFFICIENT_EXPLICIT_DATA
    assert result.reason == "explicit_title_required"
    catalog_uow.opportunities.add_initial.assert_not_awaited()
    catalog_uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_missing_assertion_batch_does_not_create_a_canonical_opportunity() -> None:
    source_item = make_source_item()
    projector, _, catalog_uow = make_projector(source_item, ())

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.INSUFFICIENT_EXPLICIT_DATA
    assert result.reason == "assertion_batch_not_found"
    catalog_uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_multiple_canonical_matches_are_reported_without_selecting_or_merging() -> None:
    source_item = make_source_item()
    first = CanonicalOpportunity.create(
        title="First",
        category="SCHOLARSHIP",
        source_item_ids=frozenset({source_item.source_item_id}),
        at=NOW,
    )
    second = CanonicalOpportunity.create(
        title="Second",
        category="SCHOLARSHIP",
        source_item_ids=frozenset({source_item.source_item_id}),
        at=NOW,
    )
    projector, _, catalog_uow = make_projector(source_item, matches=(first, second))

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.AMBIGUOUS
    assert result.opportunity is None
    assert result.candidates == (first, second)
    catalog_uow.opportunities.add_revision.assert_not_awaited()
    catalog_uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_repeated_projection_of_same_source_version_is_idempotent() -> None:
    source_item = make_source_item()
    projector, _, catalog_uow = make_projector(source_item)
    first = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))
    assert first.opportunity is not None
    catalog_uow.opportunities.matches = (first.opportunity,)
    catalog_uow.opportunities.list_current_for_source_item.return_value = (first.opportunity,)
    catalog_uow.opportunities.linked_source_version = source_item.version
    catalog_uow.opportunities.get_linked_source_item_version.return_value = source_item.version

    second = await projector.execute(
        ProjectSourceItemOpportunityCommand(source_item, projected_at=NOW + timedelta(minutes=1))
    )

    assert second.outcome is OpportunityProjectionOutcome.UNCHANGED
    assert second.opportunity == first.opportunity
    catalog_uow.opportunities.add_revision.assert_not_awaited()


@pytest.mark.asyncio
async def test_new_source_version_updates_canonical_snapshot_and_provenance() -> None:
    previous_source_item = make_source_item(version=1)
    source_item = make_source_item_version(previous_source_item, version=2)
    current = CanonicalOpportunity.create(
        title="Scholarship for African Students",
        category="SCHOLARSHIP",
        source_item_ids=frozenset({source_item.source_item_id}),
        at=NOW,
    )
    projector, _, catalog_uow = make_projector(
        source_item,
        matches=(current,),
        linked_source_version=1,
    )

    result = await projector.execute(
        ProjectSourceItemOpportunityCommand(source_item, NOW + timedelta(minutes=2))
    )

    assert result.outcome is OpportunityProjectionOutcome.UPDATED
    assert result.opportunity is not None
    assert result.opportunity.version == OpportunityVersion(2)
    assert result.opportunity.classification is not None
    assert all(item.source_item_version == 2 for item in result.opportunity.classification.evidence)
    catalog_uow.opportunities.add_revision.assert_awaited_once_with(
        result.opportunity,
        expected_previous_version=1,
    )
    catalog_uow.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_stale_source_version_is_skipped_before_canonical_mutation() -> None:
    source_item = make_source_item(version=1)
    current_source_item = make_source_item_version(source_item, version=2)
    projector, _, catalog_uow = make_projector(
        source_item,
        current_source_item=current_source_item,
    )

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.STALE_SOURCE_VERSION
    catalog_uow.opportunities.add_initial.assert_not_awaited()
    catalog_uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_non_grants_gov_source_item_is_rejected() -> None:
    source_item = make_source_item(connector_id="unapproved-rss-connector")
    projector, assertions_uow, catalog_uow = make_projector(source_item)

    with pytest.raises(InvalidValueObject, match="supported source-item connector"):
        await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert not assertions_uow.entered
    assert not catalog_uow.entered


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("connector_id", "expected_category", "title"),
    (
        ("grants-watch-funding-api-v2", "OTHER_FUNDING", "Community innovation support program"),
        ("the-stack-public-jobs-api-v1", "JOB", "Scholarship for African Students"),
        ("world-bank-procurement-notice-api-v1", "TENDER", "Scholarship for African Students"),
        ("ted-public-notices-search-api-v3", "TENDER", "Scholarship for African Students"),
    ),
)
async def test_new_official_api_connectors_use_governed_collection_classification(
    connector_id: str,
    expected_category: str,
    title: str,
) -> None:
    source_item = make_source_item(connector_id=connector_id, title=title)
    projector, assertions_uow, catalog_uow = make_projector(source_item)

    assert await projector.classify_candidate_category(source_item) == expected_category

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.CREATED
    assert result.opportunity is not None
    assert result.opportunity.category == expected_category
    assert result.opportunity.classification is not None
    assert any(item.field == "collection" for item in result.opportunity.classification.evidence)
    assert assertions_uow.entered is True
    catalog_uow.opportunities.add_initial.assert_awaited_once_with(result.opportunity)


@pytest.mark.asyncio
async def test_naive_projection_time_is_rejected_before_reading_assertions() -> None:
    source_item = make_source_item()
    projector, assertions_uow, catalog_uow = make_projector(source_item)

    with pytest.raises(InvalidValueObject, match="timezone-aware"):
        await projector.execute(
            ProjectSourceItemOpportunityCommand(
                source_item,
                datetime(2026, 12, 23, 10, 0),
            )
        )

    assert not assertions_uow.entered
    assert not catalog_uow.entered


@pytest.mark.asyncio
async def test_projects_rss_source_to_canonical_opportunity_with_application_details() -> None:
    source_item = make_source_item(connector_id="rss-atom-feed-v1")
    projector, _, catalog_uow = make_projector(source_item)

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.CREATED
    assert result.opportunity is not None
    assert result.opportunity.title == source_item.title
    assert result.opportunity.description == "Support for African graduate students."
    assert result.opportunity.application_deadline == date(2027, 1, 31)
    assert result.opportunity.application_url == "https://apply.example.org/scholarship"
    catalog_uow.opportunities.add_initial.assert_awaited_once_with(result.opportunity)


@pytest.mark.asyncio
async def test_projects_eu_funding_tenders_metadata_without_inventing_eligibility() -> None:
    source_item = make_source_item(
        connector_id="eu-funding-tenders-api-v1",
        title="Research and innovation call for artificial intelligence",
    )
    assessments = tuple(
        FieldAssertionAssessment(
            field_path=field_path,
            status=AssertionStatus.EXPLICIT,
            assertions=(make_assertion(source_item, field_path, value),),
        )
        for field_path, value in (
            ("opportunity.title", source_item.title),
            ("application.deadline", date(2027, 6, 30)),
        )
    )
    projector, _, catalog_uow = make_projector(source_item, assessments)

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.CREATED
    assert result.opportunity is not None
    assert result.opportunity.category == "RESEARCH_FUNDING"
    assert result.opportunity.application_deadline == date(2027, 6, 30)
    assert result.opportunity.application_url is None
    assert result.opportunity.classification is not None
    assert result.opportunity.classification.international_individual_eligibility == "NOT_STATED"
    assert result.opportunity.classification.student_relevance == "UNKNOWN"
    catalog_uow.opportunities.add_initial.assert_awaited_once_with(result.opportunity)


@pytest.mark.asyncio
async def test_rss_item_with_unclassified_title_does_not_create_canonical_candidate() -> None:
    source_item = make_source_item(
        connector_id="rss-atom-feed-v1",
        title="Community News and Announcements",
    )
    title_assessment = make_assessments(source_item)[0]
    projector, assertions_uow, catalog_uow = make_projector(source_item, (title_assessment,))

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.INSUFFICIENT_EXPLICIT_DATA
    assert result.reason == "rss_title_does_not_identify_an_opportunity_type"
    assert assertions_uow.entered
    assert not catalog_uow.entered
    catalog_uow.opportunities.add_initial.assert_not_awaited()
    catalog_uow.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_candidate_category_classifier_matches_the_canonical_projector_policy() -> None:
    source_item = make_source_item()
    projector, assertions_uow, _ = make_projector(source_item)

    category = await projector.classify_candidate_category(source_item)

    assert category == "SCHOLARSHIP"
    assert assertions_uow.entered is True
    assert assertions_uow.source_assertions.request == {
        "source_item_id": source_item.source_item_id,
        "source_item_version": source_item.version,
        "analyzer_version": ANALYZER_VERSION,
        "prompt_version": PROMPT_VERSION,
        "schema_version": SCHEMA_VERSION,
    }


@pytest.mark.asyncio
async def test_candidate_category_classifier_returns_unclassified_without_explicit_title() -> None:
    source_item = make_source_item()
    assessments = tuple(
        item for item in make_assessments(source_item) if item.field_path != "opportunity.title"
    )
    projector, _, _ = make_projector(source_item, assessments)

    assert await projector.classify_candidate_category(source_item) == "UNCLASSIFIED"


@pytest.mark.asyncio
async def test_jobicy_candidate_classifier_uses_connector_owned_remote_jobs_collection() -> None:
    source_item = make_source_item(
        connector_id="jobicy-public-jobs-api-v1",
        title="Software Engineer",
    )
    source_item = replace(
        source_item,
        snippet=json.dumps(
            {
                "provider": "Jobicy",
                "collection": "remote_jobs",
                "provider_job_id": 173747,
                "employer": "Example Remote Inc.",
                "excerpt": "Build reliable systems remotely.",
                "geographic_eligibility": "Worldwide",
            }
        ),
    )
    assessments = JobicyMetadataExtractor().extract(source_item, extracted_at=NOW)
    projector, assertions_uow, _ = make_projector(source_item, assessments)

    category = await projector.classify_candidate_category(source_item)

    assert category == "JOB"
    assert assertions_uow.entered is True


@pytest.mark.asyncio
async def test_projects_jobicy_remote_job_without_inventing_candidate_eligibility() -> None:
    source_item = make_source_item(
        connector_id="jobicy-public-jobs-api-v1",
        title="Software Engineer",
    )
    source_item = replace(
        source_item,
        snippet=json.dumps(
            {
                "provider": "Jobicy",
                "collection": "remote_jobs",
                "provider_job_id": 173747,
                "employer": "Example Remote Inc.",
                "excerpt": "Build reliable systems remotely.",
                "geographic_eligibility": "Worldwide",
            }
        ),
    )
    assessments = JobicyMetadataExtractor().extract(source_item, extracted_at=NOW)
    projector, _, catalog_uow = make_projector(source_item, assessments)

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.CREATED
    assert result.opportunity is not None
    assert result.opportunity.category == "JOB"
    assert result.opportunity.title == "Software Engineer"
    assert result.opportunity.classification is not None
    assert result.opportunity.classification.target_audience == "NOT_SPECIFIED"
    assert result.opportunity.classification.international_individual_eligibility == "NOT_STATED"
    assert result.opportunity.classification.international_organization_eligibility == "NOT_STATED"
    assert result.opportunity.classification.student_relevance == "UNKNOWN"
    catalog_uow.opportunities.add_initial.assert_awaited_once_with(result.opportunity)


@pytest.mark.asyncio
async def test_candidate_category_classifier_rejects_unsupported_connector() -> None:
    source_item = make_source_item(connector_id="unknown-connector")
    projector, assertions_uow, _ = make_projector(source_item)

    with pytest.raises(InvalidValueObject, match="supported source-item connector"):
        await projector.classify_candidate_category(source_item)

    assert assertions_uow.entered is False


@pytest.mark.asyncio
async def test_projects_himalayas_remote_job_without_inventing_candidate_eligibility() -> None:
    source_item = make_source_item(
        connector_id="himalayas-remote-jobs-public-api-v1",
        title="Product Owner",
    )
    source_item = replace(
        source_item,
        snippet=json.dumps(
            {
                "provider": "Himalayas",
                "collection": "remote_jobs",
                "provider_job_id": "example-co/product-owner",
                "company_name": "Example Co",
                "employment_type": "Full-time",
                "seniority": "Mid-level",
                "location_restrictions": [],
                "timezone_restrictions": [],
                "application_link": "https://apply.example.test/product-owner",
                "status_verified_open": True,
            }
        ),
    )
    assessments = HimalayasMetadataExtractor().extract(source_item, extracted_at=NOW)
    projector, _, catalog_uow = make_projector(source_item, assessments)

    result = await projector.execute(ProjectSourceItemOpportunityCommand(source_item, NOW))

    assert result.outcome is OpportunityProjectionOutcome.CREATED
    assert result.opportunity is not None
    assert result.opportunity.category == "JOB"
    assert result.opportunity.title == "Product Owner"
    assert result.opportunity.organizer == "Example Co"
    assert result.opportunity.classification is not None
    assert result.opportunity.classification.target_audience == "NOT_SPECIFIED"
    assert result.opportunity.classification.international_individual_eligibility == "NOT_STATED"
    assert result.opportunity.classification.student_relevance == "UNKNOWN"
    catalog_uow.opportunities.add_initial.assert_awaited_once_with(result.opportunity)


@pytest.mark.asyncio
async def test_edx_catalog_course_projects_as_learning_resource_from_source_identity() -> None:
    source_item = make_source_item(
        connector_id="edx-course-catalog-api-v1",
        title="Introduction to Computer Science",
    )
    projector, _, catalog_uow = make_projector(source_item)

    candidate_category = await projector.classify_candidate_category(source_item)
    result = await projector.execute(
        ProjectSourceItemOpportunityCommand(source_item=source_item, projected_at=NOW)
    )

    assert candidate_category == "LEARNING_RESOURCE"
    assert result.outcome is OpportunityProjectionOutcome.CREATED
    assert result.opportunity is not None
    assert result.opportunity.category == "LEARNING_RESOURCE"
    assert result.opportunity.title == "Introduction to Computer Science"
    assert result.opportunity.organizer == "Example Agency"
    assert result.opportunity.application_url == "https://apply.example.org/scholarship"
    catalog_uow.opportunities.add_initial.assert_awaited_once()
    catalog_uow.commit.assert_awaited_once()
