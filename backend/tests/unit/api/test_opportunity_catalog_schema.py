"""The catalog API publishes the exact versioned classification contract."""

from dataclasses import asdict
from datetime import UTC, datetime
from uuid import uuid4

from opportunity_agent.api.schemas.responses.opportunity_catalog import (
    OpportunityCatalogItemResponse,
)
from opportunity_agent.domain.opportunities.policies import OpportunityRelevancePolicy


def test_catalog_item_schema_serializes_explainable_classification() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Postdoctoral Research Fellowship",
        metadata={
            "applicant_types": ["Others"],
            "eligibility_text": (
                "Proposals must be submitted by the individual. Must be a U.S. citizen."
            ),
            "award_floor": "$50,000",
        },
    )

    item = OpportunityCatalogItemResponse.model_validate(
        {
            "source_item_id": uuid4(),
            "source_id": uuid4(),
            "external_id": "12345",
            "title": "Postdoctoral Research Fellowship",
            "agency": "Research Agency",
            "publication_url": "https://www.grants.gov/search-results-detail/12345",
            "published_at": "2026-12-01",
            "source_updated_at": "2026-12-02",
            "retrieved_at": datetime.now(UTC),
            "metadata": {"applicant_types": ["Others"]},
            "classification": asdict(classification),
            "attribution": "Source attribution notice.",
        }
    )

    assert item.classification.classifier_version == "1.0.0"
    assert item.classification.target_audience == "INDIVIDUALS"
    assert item.classification.student_relevance == "EARLY_CAREER_RESEARCH"
    assert item.classification.international_individual_eligibility == "EXPLICITLY_RESTRICTED"
    assert item.classification.evidence
