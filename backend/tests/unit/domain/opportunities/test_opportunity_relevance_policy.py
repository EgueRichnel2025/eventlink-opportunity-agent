"""Explainable opportunity-relevance classification tests."""

from opportunity_agent.domain.opportunities.policies import OpportunityRelevancePolicy


def test_postdoctoral_fellowship_is_individual_research_but_us_restricted() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Postdoctoral Research Fellowships in Biology (PRFB)",
        metadata={
            "applicant_types": [
                "Others (see text field entitled Additional Information for clarification)"
            ],
            "eligibility_text": (
                "Proposals must be submitted by the individual, not the host institution, "
                "and awards are made directly to Fellows. Must be a U.S. citizen, U.S. national, "
                "or U.S. permanent resident. Each fellow must affiliate with a U.S. or "
                "international host institution."
            ),
            "award_floor": "$220,000",
            "cost_sharing": False,
        },
    )

    assert classification.target_audience == "INDIVIDUALS"
    assert "INDIVIDUALS" in classification.audience_segments
    assert classification.student_relevance == "EARLY_CAREER_RESEARCH"
    assert classification.student_relevance_score == 70
    assert classification.international_individual_eligibility == "EXPLICITLY_RESTRICTED"
    assert classification.international_organization_eligibility == "NOT_STATED"
    assert classification.funding_coverage == "AWARD_AMOUNT_PUBLISHED"
    assert classification.confidence == "HIGH"
    assert any("citoyenneté" in item.explanation for item in classification.evidence)


def test_university_scholarship_support_is_indirect_not_direct_student_access() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="University Nuclear Leadership Program — Scholarship and Fellowship Support",
        metadata={
            "applicant_types": [
                "Public and State controlled institutions of higher education",
                "Private institutions of higher education",
            ],
            "eligibility_text": None,
            "funding_instruments": ["Cooperative Agreement"],
            "award_ceiling": "3,000,000",
        },
    )

    assert classification.target_audience == "ORGANIZATIONS"
    assert classification.audience_segments == ("HIGHER_EDUCATION_INSTITUTIONS",)
    assert classification.student_relevance == "INDIRECT_INSTITUTIONAL"
    assert classification.student_relevance_score == 30
    assert classification.international_individual_eligibility == "NOT_STATED"
    assert classification.international_organization_eligibility == "NOT_STATED"
    assert classification.funding_coverage == "AWARD_AMOUNT_PUBLISHED"
    assert classification.confidence == "MEDIUM"


def test_individual_proposer_is_not_misclassified_as_host_institution_applicant() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Postdoctoral Research Fellowships in Biology",
        metadata={
            "applicant_types": ["Others (see additional information for clarification)"],
            "eligibility_text": (
                "Proposals must be submitted by the individual, not the host institution, "
                "and awards are made directly to Fellows. Each Fellow must affiliate with "
                "an appropriate U.S. or international host institution."
            ),
        },
    )

    assert classification.target_audience == "INDIVIDUALS"
    assert classification.audience_segments == ("INDIVIDUALS", "RESEARCHERS")
    assert classification.student_relevance == "EARLY_CAREER_RESEARCH"


def test_generic_applicant_type_uses_explicit_who_may_submit_list() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Cybersecurity Innovation for Cyberinfrastructure",
        metadata={
            "applicant_types": ["Others (see additional information for clarification)"],
            "eligibility_text": (
                "Who May Submit Proposals: Proposals may only be submitted by the following: "
                "Non-profit, non-academic organizations and Institutions of Higher Education."
            ),
        },
    )

    assert classification.target_audience == "ORGANIZATIONS"
    assert "NONPROFIT_ORGANIZATIONS" in classification.audience_segments
    assert "HIGHER_EDUCATION_INSTITUTIONS" in classification.audience_segments


def test_foreign_organization_exclusion_is_not_confused_with_component_permission() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Research Enhancement Award Program",
        metadata={
            "applicant_types": ["Private institutions of higher education"],
            "eligibility_text": (
                "Non-domestic (non-U.S.) Entities (Foreign Organizations) are not "
                "eligible to apply. "
                "Foreign components, as defined by the source, are allowed."
            ),
        },
    )

    assert classification.international_organization_eligibility == "EXPLICITLY_RESTRICTED"
    assert classification.international_individual_eligibility == "NOT_STATED"
    assert classification.foreign_components_allowed is True
    assert any("ne signifie pas" in item.explanation for item in classification.evidence)


def test_explicit_international_individuals_are_identified_but_not_assumed_from_silence() -> None:
    allowed = OpportunityRelevancePolicy.classify(
        title="International research fellowship",
        metadata={
            "applicant_types": ["Individuals"],
            "eligibility_text": "International applicants are eligible to apply.",
        },
    )
    unknown = OpportunityRelevancePolicy.classify(
        title="Research fellowship",
        metadata={"applicant_types": ["Individuals"], "eligibility_text": ""},
    )

    assert allowed.international_individual_eligibility == "EXPLICITLY_ALLOWED"
    assert unknown.international_individual_eligibility == "NOT_STATED"
    assert unknown.student_relevance == "EARLY_CAREER_RESEARCH"


def test_funding_coverage_is_never_inferred_from_award_amount_or_no_cost_sharing() -> None:
    amount_only = OpportunityRelevancePolicy.classify(
        title="Research award",
        metadata={"award_ceiling": "$100,000", "cost_sharing": False},
    )
    cost_share = OpportunityRelevancePolicy.classify(
        title="Research award",
        metadata={"cost_sharing": True},
    )
    fully_funded = OpportunityRelevancePolicy.classify(
        title="Fully funded graduate scholarship",
        metadata={"applicant_types": ["Individuals"]},
    )

    assert amount_only.funding_coverage == "AWARD_AMOUNT_PUBLISHED"
    assert cost_share.funding_coverage == "COST_SHARING_REQUIRED"
    assert fully_funded.funding_coverage == "FULLY_FUNDED_EXPLICIT"


def test_classifier_handles_missing_metadata_without_inventing_audiences_or_scores() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="General opportunity",
        metadata={},
    )

    assert classification.target_audience == "NOT_SPECIFIED"
    assert classification.audience_segments == ()
    assert classification.student_relevance == "UNKNOWN"
    assert classification.student_relevance_score is None
    assert classification.international_individual_eligibility == "NOT_STATED"
    assert classification.international_organization_eligibility == "NOT_STATED"
    assert classification.funding_coverage == "NOT_SPECIFIED"
    assert classification.confidence == "LOW"
    assert classification.evidence == ()
