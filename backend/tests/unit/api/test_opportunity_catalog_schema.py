"""The catalog API publishes the exact versioned classification contract."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from opportunity_agent.api.schemas.responses.opportunity_catalog import (
    OpportunityCatalogItemResponse,
    OpportunityCatalogPageResponse,
    OpportunityClassificationEvidenceResponse,
    OpportunityClassificationResponse,
)
from opportunity_agent.api.v1.opportunities import _classification_response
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
            "classification": _classification_response(classification),
            "attribution": "Source attribution notice.",
        }
    )

    assert item.classification.classifier_version == "1.0.0"
    assert item.classification.target_audience == "INDIVIDUALS"
    assert item.classification.student_relevance == "EARLY_CAREER_RESEARCH"
    assert item.classification.international_individual_eligibility == "EXPLICITLY_RESTRICTED"
    assert item.classification.eligibility_notice is None
    assert item.classification.evidence
    assert all(
        set(evidence.model_dump()) == {"field", "explanation"}
        for evidence in item.classification.evidence
    )


def test_catalog_response_schemas_reject_unknown_properties() -> None:
    response_models = (
        OpportunityClassificationEvidenceResponse,
        OpportunityClassificationResponse,
        OpportunityCatalogItemResponse,
        OpportunityCatalogPageResponse,
    )

    for response_model in response_models:
        with pytest.raises(ValidationError) as error:
            response_model.model_validate({"unexpected_property": "must be rejected"})

        assert any(issue["type"] == "extra_forbidden" for issue in error.value.errors())


def test_catalog_openapi_schema_is_closed_at_every_level() -> None:
    schema = OpportunityCatalogPageResponse.model_json_schema()

    assert schema["additionalProperties"] is False
    assert schema["required"] == ["items", "limit", "offset", "has_more"]
    assert schema["$defs"]
    assert all(
        definition["additionalProperties"] is False for definition in schema["$defs"].values()
    )


def test_catalog_exposes_exact_warning_when_eligibility_is_unknown() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Graduate scholarship opportunity",
        metadata={},
    )

    response = _classification_response(classification)

    assert response.eligibility_notice == (
        "Éligibilité : informations à confirmer. La source ne permet pas de déterminer "
        "avec certitude si votre profil correspond aux candidats admissibles. "
        "Consultez les conditions officielles avant de postuler."
    )


def test_institution_only_funding_is_not_labelled_as_an_individual_scholarship() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="University Scholarship Support Program",
        metadata={
            "applicant_types": ["Universities and institutions of higher education"],
        },
    )

    response = _classification_response(classification)

    assert response.opportunity_type == "INSTITUTIONAL_FUNDING"
    assert response.eligibility_notice is None
