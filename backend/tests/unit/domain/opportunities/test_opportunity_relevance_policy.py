"""Explainable opportunity-relevance classification tests."""

import pytest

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
    assert classification.opportunity_type == "INSTITUTIONAL_FUNDING"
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


def test_mooc_and_course_titles_are_classified_as_learning_resources() -> None:
    for title in (
        "Introduction to Robotics — Online Course",
        "MOOC de mathématiques pour débutants",
        "Professional Data Science Certification",
        "Parcours de formation en intelligence artificielle",
    ):
        classification = OpportunityRelevancePolicy.classify(title=title, metadata={})
        assert classification.opportunity_type == "LEARNING_RESOURCE"


def test_workshop_remains_a_training_opportunity_not_a_course_catalog_item() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Robotics Workshop for Beginners", metadata={}
    )
    assert classification.opportunity_type == "TRAINING"


def test_generic_applicant_type_uses_explicit_grants_gov_accepted_applicant_list() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="BJA FY 2026 Second Chance Act Training and Technical Assistance Program",
        metadata={
            "applicant_types": [
                (
                    'Others (see text field entitled "Additional Information on Eligibility" '
                    "for clarification)"
                )
            ],
            "eligibility_text": (
                "Only applicants that received an official invitation letter from BJA are able "
                "and eligible to apply. Applications will only be accepted from the following: "
                "The Council of State Governments"
            ),
            "funding_instruments": ["Cooperative Agreement"],
            "award_floor": "0",
            "award_ceiling": "605,000",
            "cost_sharing": False,
        },
    )

    assert classification.target_audience == "ORGANIZATIONS"
    assert "GOVERNMENTS" in classification.audience_segments
    assert classification.student_relevance == "INSTITUTIONAL"
    assert classification.opportunity_type == "INSTITUTIONAL_FUNDING"
    assert classification.confidence == "HIGH"
    assert classification.evidence[0].field == "eligibility_text"


def test_grant_describing_training_is_not_misclassified_as_a_training_course() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Training-based Workforce Development for Advanced Cyberinfrastructure",
        metadata={
            "applicant_types": [
                (
                    'Others (see text field entitled "Additional Information on Eligibility" '
                    "for clarification)"
                )
            ],
            "eligibility_text": (
                "Who May Serve as PI: All proposals shall include at least one PI/co-PI "
                "with expertise relevant to advanced cyberinfrastructure."
            ),
            "funding_instruments": ["Grant"],
            "funding_categories": ["Science and Technology and other Research and Development"],
            "award_ceiling": "1,000,000",
            "cost_sharing": False,
        },
    )

    assert classification.opportunity_type == "RESEARCH_FUNDING"
    assert classification.target_audience == "NOT_SPECIFIED"
    assert classification.student_relevance == "UNKNOWN"
    assert classification.confidence == "MEDIUM"


def test_invitation_for_organizational_applications_is_not_presented_as_student_training() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Facilitating Behavior Change Training for Trainers",
        metadata={
            "applicant_types": ["Others"],
            "eligibility_text": (
                "NIC invites applications from nonprofit organizations, for-profit "
                "organizations, and institutions of higher education."
            ),
            "funding_instruments": ["Cooperative Agreement"],
            "award_ceiling": "150,000",
        },
    )

    assert classification.target_audience == "ORGANIZATIONS"
    assert classification.opportunity_type == "INSTITUTIONAL_FUNDING"
    assert classification.student_relevance == "INSTITUTIONAL"


def test_anpe_partner_collection_is_classified_as_job_without_eligibility_guess() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Responsable du plaidoyer et des campagnes humanitaires",
        metadata={
            "collection": "partner_offers",
            "publisher": "ANPE Bénin — SIC@",
            "employer": "Organisation partenaire",
        },
    )

    assert classification.opportunity_type == "JOB"
    assert classification.target_audience == "NOT_SPECIFIED"
    assert classification.international_individual_eligibility == "NOT_STATED"
    assert classification.international_organization_eligibility == "NOT_STATED"
    assert classification.student_relevance == "UNKNOWN"
    assert any(item.field == "collection" for item in classification.evidence)


def test_publisher_category_can_classify_competitions_without_inventing_eligibility() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="AfricaTech Prize 2027 for African Startups",
        metadata={"source_category": "Contests"},
    )

    assert classification.opportunity_type == "COMPETITION"
    assert classification.target_audience == "NOT_SPECIFIED"
    assert classification.international_individual_eligibility == "NOT_STATED"
    assert any(item.field == "source_category" for item in classification.evidence)


def test_edx_catalog_collection_classifies_course_as_learning_resource_without_title_keyword() -> (
    None
):
    classification = OpportunityRelevancePolicy.classify(
        title="Introduction to Computer Science",
        metadata={
            "collection": "learning_courses",
            "provider": "edX",
            "subjects": ["Computer Science", "Programming"],
        },
    )

    assert classification.opportunity_type == "LEARNING_RESOURCE"
    assert classification.target_audience == "NOT_SPECIFIED"
    assert classification.international_individual_eligibility == "NOT_STATED"
    assert classification.funding_coverage == "NOT_SPECIFIED"
    assert any(item.field == "collection" for item in classification.evidence)


def test_jubajobs_local_jobs_collection_is_classified_as_job_not_assumed_remote() -> None:
    result = OpportunityRelevancePolicy.classify(
        title="Property Management Assistant",
        metadata={"collection": "jobs", "location": "Juba, SS"},
    )
    assert result.opportunity_type == "JOB"


@pytest.mark.parametrize(
    ("title", "category", "expected"),
    [
        ("Masters Funding Programme", "Scholarship", "SCHOLARSHIP"),
        ("Research Leaders Programme", "Fellowship", "FELLOWSHIP"),
        ("Graduate Trainee Opening", "Internship", "INTERNSHIP"),
        ("Renewable Energy Workshop", "Training & Courses", "TRAINING"),
        ("AfricaTech Prize 2027", "Grant & Competition", "COMPETITION"),
    ],
)
def test_jubajobs_opportunity_categories_drive_only_supported_classification(
    title: str,
    category: str,
    expected: str,
) -> None:
    result = OpportunityRelevancePolicy.classify(
        title=title,
        metadata={"source_category": category},
    )
    assert result.opportunity_type == expected


def test_jubajobs_tender_feed_is_classified_separately_from_employment() -> None:
    tender = OpportunityRelevancePolicy.classify(
        title="Consultancy Services for Third Party Monitor",
        metadata={"collection": "tenders", "source_category": "Consulting Services"},
    )
    job = OpportunityRelevancePolicy.classify(
        title="Programme Manager",
        metadata={"collection": "jobs", "location": "Juba, SS"},
    )
    assert tender.opportunity_type == "TENDER"
    assert job.opportunity_type == "JOB"


def test_grants_watch_funding_registry_fallback_is_not_left_unclassified() -> None:
    classification = OpportunityRelevancePolicy.classify(
        title="Pragati: AI for Impact",
        metadata={
            "provider": "Grants.watch",
            "collection": "funding_calls",
            "award_ceiling": "Up to $50,000",
        },
    )

    assert classification.opportunity_type == "OTHER_FUNDING"
    assert classification.funding_coverage == "AWARD_AMOUNT_PUBLISHED"
