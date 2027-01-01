"""Deterministic opportunity classification based only on explicit source metadata."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from html import unescape
from typing import cast

from opportunity_agent.domain.opportunities.value_objects.opportunity_classification import (
    ClassificationEvidence,
    OpportunityClassification,
)

_TEXT = re.compile(r"\s+")
_INDIVIDUAL = re.compile(r"\b(?:individuals?|persons?)\b", re.IGNORECASE)
_STUDENT = re.compile(
    r"\b(?:students?|undergraduates?|graduate students?|scholarships?|"
    r"internships?|traineeships?)\b",
    re.IGNORECASE,
)
_RESEARCHER = re.compile(
    r"\b(?:postdoctoral|post-doc|research fellows?|early-career researchers?)\b",
    re.IGNORECASE,
)
_ORGANIZATION = re.compile(
    r"\b(?:organizations?|organisations?|institutions?|universit(?:y|ies)|colleges?|"
    r"non.?profits?|business(?:es)?|companies|small businesses|governments?|"
    r"school districts|authorities|laboratories|research centers?|"
    r"research centres?|museums?|hospitals?|consortia)\b",
    re.IGNORECASE,
)
_HIGHER_EDUCATION = re.compile(
    r"\b(?:institutions? of higher education|universit(?:y|ies)|colleges?|"
    r"higher education institutions?|graduate schools?)\b",
    re.IGNORECASE,
)
_NONPROFIT = re.compile(r"\bnon.?profits?|501\s*\(c\)\s*\(3\)|charities\b", re.IGNORECASE)
_BUSINESS = re.compile(
    r"\b(?:small businesses?|for.?profit organizations?|companies|businesses)\b", re.IGNORECASE
)
_GOVERNMENT = re.compile(
    r"\b(?:governments?|municipal(?:ities)?|count(?:y|ies)|tribal governments?)\b", re.IGNORECASE
)
_RESEARCH_ORG = re.compile(
    r"\b(?:research laboratories|research centers?|research centres?|observatories)\b",
    re.IGNORECASE,
)
_HEALTHCARE = re.compile(
    r"\b(?:hospitals?|health systems?|healthcare institutions?)\b", re.IGNORECASE
)

_INDIVIDUAL_ALLOWED = (
    re.compile(
        r"\b(?:international|foreign)\s+(?:individual\s+)?applicants?\b.{0,100}\b"
        r"(?:eligible|may apply|can apply|encouraged to apply)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\bnon[-\s]?u\.?s\.?\s+(?:citizens?|nationals?)\b.{0,100}\b"
        r"(?:eligible|may apply|can apply)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(r"\bapplicants? from (?:any|all) countries\b", re.IGNORECASE),
    re.compile(r"\bcitizens? of (?:any|all) countries\b", re.IGNORECASE),
    re.compile(
        r"\ball nationalities\b.{0,100}\b(?:eligible|may apply)\b", re.IGNORECASE | re.DOTALL
    ),
)
_INDIVIDUAL_RESTRICTED = (
    re.compile(r"\bmust be (?:a )?u\.?s\.? citizen\b", re.IGNORECASE),
    re.compile(r"\bmust be (?:a )?u\.?s\.? national\b", re.IGNORECASE),
    re.compile(r"\bmust be (?:a )?u\.?s\.? permanent resident\b", re.IGNORECASE),
    re.compile(r"\bonly (?:u\.?s\.? citizens?|u\.?s\.? nationals?)\b", re.IGNORECASE),
    re.compile(r"\bu\.?s\.? citizenship (?:is )?required\b", re.IGNORECASE),
    re.compile(r"\bpermanent residency (?:in the )?u\.?s\.? (?:is )?required\b", re.IGNORECASE),
    re.compile(r"\bmust hold (?:a )?green card\b", re.IGNORECASE),
)
_ORGANIZATION_ALLOWED = re.compile(
    r"\b(?:foreign|international|non[-\s]?u\.?s\.?)\s+"
    r"(?:organizations?|organisations?|institutions?|entities)\s+"
    r"(?:(?:are|may be|can be)\s+)?(?:eligible|permitted|allowed|may apply|can apply)\b",
    re.IGNORECASE,
)
_ORGANIZATION_RESTRICTED = re.compile(
    r"\b(?:foreign organizations?|foreign organisations?|foreign entities?|"
    r"non[-\s]?u\.?s\.? entities?|non[-\s]?domestic\s*\(\s*non[-\s]?u\.?s\.?\s*\)\s*entities?)\b"
    r".{0,180}\b(?:not eligible|ineligible|may not apply|not permitted)\b",
    re.IGNORECASE | re.DOTALL,
)
_US_BASED_ORGANIZATION = re.compile(
    r"\b(?:organizations?|organisations?|institutions?|non.?profit organizations?|"
    r"laboratories|campus|institution of higher education)\b.{0,180}\b"
    r"(?:located|based|accredited)\s+(?:in|within)\s+(?:the\s+)?"
    r"(?:u\.?s\.?|united states)\b",
    re.IGNORECASE | re.DOTALL,
)
_FOREIGN_COMPONENTS_ALLOWED = re.compile(
    r"\bforeign components?\b.{0,140}\b(?:are )?allowed\b",
    re.IGNORECASE | re.DOTALL,
)
_FULL_FUNDING = re.compile(
    r"\b(?:fully funded|full funding|full[- ]ride scholarship|100\s*%\s*funded)\b",
    re.IGNORECASE,
)
_PARTIAL_FUNDING = re.compile(
    r"\b(?:partially funded|partial funding|partial scholarship|partial tuition coverage)\b",
    re.IGNORECASE,
)


def _text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return _TEXT.sub(" ", unescape(value)).strip()


def _strings(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        normalized = _text(value)
        return (normalized,) if normalized else ()
    if not isinstance(value, (list, tuple)):
        return ()
    items = cast(Iterable[object], value)
    return tuple(text for item in items if (text := _text(item)))


def _has_any(patterns: tuple[re.Pattern[str], ...], text: str) -> bool:
    return any(pattern.search(text) is not None for pattern in patterns)


def _status(allowed: bool, restricted: bool) -> str:
    if allowed and restricted:
        return "CONFLICTING_SIGNALS"
    if allowed:
        return "EXPLICITLY_ALLOWED"
    if restricted:
        return "EXPLICITLY_RESTRICTED"
    return "NOT_STATED"


class OpportunityRelevancePolicy:
    """Classify source records without guessing missing eligibility or funding facts."""

    VERSION = "1.0.0"

    @classmethod
    def classify(
        cls,
        *,
        title: str | None,
        metadata: Mapping[str, object],
    ) -> OpportunityClassification:
        title_text = _text(title or "")
        title_lower = title_text.casefold()
        collection = _text(metadata.get("collection"))
        is_partner_employment_offer = collection in {"partner_offers", "remote_jobs", "jobs"}
        is_learning_course = collection == "learning_courses"
        is_tender = collection == "tenders"
        applicant_types = _strings(metadata.get("applicant_types"))
        eligibility = _text(metadata.get("eligibility_text"))
        funding_instruments = _strings(metadata.get("funding_instruments"))
        funding_categories = _strings(metadata.get("funding_categories"))
        source_category = _text(metadata.get("source_category")).casefold()
        applicant_type_text = " ".join(applicant_types)
        # A host institution is not necessarily the applicant (e.g. a postdoctoral fellow).
        eligibility_applicant_text = re.sub(
            r"\b(?:host|sponsoring|partner) institutions?\b",
            " ",
            eligibility,
            flags=re.IGNORECASE,
        )
        full_text = " ".join((title_text, eligibility))

        individual_applicant = _INDIVIDUAL.search(applicant_type_text) is not None
        explicit_individual_submission = bool(
            re.search(
                r"(?:submitted|made) by the individual|individual applicants? may apply|"
                r"awards? (?:are )?made directly to (?:the )?(?:individuals?|fellows?)",
                eligibility,
                re.IGNORECASE,
            )
        )
        individual_applicant = individual_applicant or explicit_individual_submission
        applicant_types_are_generic = bool(applicant_types) and all(
            "others" in item.casefold() or "unrestricted" in item.casefold()
            for item in applicant_types
        )
        has_explicit_applicant_list = bool(
            re.search(
                r"who may submit proposals|proposals may only be submitted by the following|"
                r"eligible applicants include|"
                r"applications? will only be accepted from the following|"
                r"(?:invites?|accepts?|seeks?) applications? from|"
                r"only the organizations? (?:specified|listed|identified)|"
                r"eligible applicants? (?:are|include)",
                eligibility,
                re.IGNORECASE,
            )
        )
        if explicit_individual_submission:
            audience_text = applicant_type_text
        elif applicant_types_are_generic and has_explicit_applicant_list:
            audience_text = eligibility_applicant_text
        elif applicant_types_are_generic:
            audience_text = applicant_type_text
        else:
            audience_text = applicant_type_text
        organization_applicant = _ORGANIZATION.search(audience_text) is not None
        unrestricted_entity_types = any(
            "unrestricted" in value.casefold() for value in applicant_types
        )

        segments: list[str] = []
        if individual_applicant:
            segments.append("INDIVIDUALS")
        explicit_student_segment = bool(
            re.search(
                r"\b(?:students?|undergraduates?|graduate students?)\b", full_text, re.IGNORECASE
            )
        ) or ("SCHOLARSHIP" in title_text.upper() and individual_applicant)
        if explicit_student_segment:
            segments.append("STUDENTS")
        if _RESEARCHER.search(full_text):
            segments.append("RESEARCHERS")
        if _HIGHER_EDUCATION.search(audience_text):
            segments.append("HIGHER_EDUCATION_INSTITUTIONS")
            organization_applicant = True
        if _NONPROFIT.search(audience_text):
            segments.append("NONPROFIT_ORGANIZATIONS")
            organization_applicant = True
        if _BUSINESS.search(audience_text):
            segments.append("BUSINESSES")
            organization_applicant = True
        if _GOVERNMENT.search(audience_text):
            segments.append("GOVERNMENTS")
            organization_applicant = True
        if _RESEARCH_ORG.search(audience_text):
            segments.append("RESEARCH_ORGANIZATIONS")
            organization_applicant = True
        if _HEALTHCARE.search(audience_text):
            segments.append("HEALTHCARE_ORGANIZATIONS")
            organization_applicant = True
        if organization_applicant and not any(
            segment in segments
            for segment in (
                "HIGHER_EDUCATION_INSTITUTIONS",
                "NONPROFIT_ORGANIZATIONS",
                "BUSINESSES",
                "GOVERNMENTS",
                "RESEARCH_ORGANIZATIONS",
                "HEALTHCARE_ORGANIZATIONS",
            )
        ):
            segments.append("OTHER_ORGANIZATIONS")

        if individual_applicant and organization_applicant:
            target_audience = "INDIVIDUALS_AND_ORGANIZATIONS"
        elif individual_applicant:
            target_audience = "INDIVIDUALS"
        elif organization_applicant:
            target_audience = "ORGANIZATIONS"
        elif unrestricted_entity_types:
            target_audience = "UNRESTRICTED_ENTITY_TYPES"
            segments.append("UNRESTRICTED_ENTITY_TYPES")
        else:
            target_audience = "NOT_SPECIFIED"

        category_text = " ".join((title_lower, " ".join(funding_categories).casefold()))
        if is_partner_employment_offer:
            # Only allowlisted employment collections may set this classification;
            # provider records are not reinterpreted as grants or training.
            opportunity_type = "JOB"
        elif is_learning_course:
            # The provider contract identifies these records as catalogued learning courses;
            # course titles need not contain generic words such as "training" or "MOOC".
            opportunity_type = "LEARNING_RESOURCE"
        elif is_tender or source_category in {"tender", "tenders", "procurement"}:
            opportunity_type = "TENDER"
        elif re.search(r"\bscholarships?\b", title_lower) or source_category in {
            "scholarship",
            "scholarships",
        }:
            # Institutional grants mentioning scholarships are not individual scholarships.
            opportunity_type = (
                "INSTITUTIONAL_FUNDING"
                if organization_applicant and not individual_applicant
                else "SCHOLARSHIP"
            )
        elif re.search(r"\bfellowships?\b", title_lower) or source_category in {
            "fellowship",
            "fellowships",
        }:
            opportunity_type = "FELLOWSHIP"
        elif re.search(r"\binternships?\b", title_lower) or source_category in {
            "internship",
            "internships",
        }:
            opportunity_type = "INTERNSHIP"
        elif funding_instruments and (
            _text(metadata.get("award_floor"))
            or _text(metadata.get("award_ceiling"))
            or isinstance(metadata.get("cost_sharing"), bool)
        ):
            # On Grants.gov, "training" in a title often describes the funded project,
            # not a course or a place a student can enroll in. A grant mechanism plus
            # an award range/cost-share field is stronger evidence of a funding call.
            if organization_applicant and not individual_applicant:
                opportunity_type = "INSTITUTIONAL_FUNDING"
            elif re.search(
                r"\b(?:research|clinical trial|laborator|science and technology)\b", category_text
            ):
                opportunity_type = "RESEARCH_FUNDING"
            else:
                opportunity_type = "OTHER_FUNDING"
        elif source_category in {
            "contests",
            "contest",
            "competitions",
            "competition",
            "grant & competition",
        } or re.search(r"\b(?:contests?|competitions?|prizes?|challenges?|awards?)\b", title_lower):
            opportunity_type = "COMPETITION"
        elif re.search(r"\bconferences?\b", title_lower):
            opportunity_type = "CONFERENCE"
        elif re.search(
            r"\b(?:moocs?|online courses?|courses?|certifications?|certificate programs?|"
            r"learning paths?|university programs?|academic programs?|cours en ligne|"
            r"formations certifiantes|certifications professionnelles|parcours de formation)\b",
            title_lower,
        ):
            opportunity_type = "LEARNING_RESOURCE"
        elif source_category in {"training", "trainings", "training & courses"} or re.search(
            r"\b(?:training|trainings|workshops?|bootcamps?|formations?)\b", title_lower
        ):
            opportunity_type = "TRAINING"
        elif collection == "funding_calls":
            # Grants.watch's API is a registry of funding calls; retain this
            # source-level fact when a title does not identify a narrower type.
            opportunity_type = "OTHER_FUNDING"
        elif re.search(r"\b(?:small business|startup|start-up|entrepreneur)\b", category_text):
            opportunity_type = "BUSINESS_SUPPORT"
        elif re.search(
            r"\b(?:research|clinical trial|laborator|science and technology)\b", category_text
        ):
            opportunity_type = "RESEARCH_FUNDING"
        elif funding_instruments:
            opportunity_type = "OTHER_FUNDING"
        else:
            opportunity_type = "UNCLASSIFIED"

        student_specific_title = bool(_STUDENT.search(title_text))
        researcher_title = bool(_RESEARCHER.search(title_text)) or bool(
            re.search(r"\bfellowships?\b", title_text, re.IGNORECASE)
        )
        student_specific_eligibility = bool(_STUDENT.search(eligibility))
        if student_specific_title and organization_applicant and not individual_applicant:
            student_relevance = "INDIRECT_INSTITUTIONAL"
            student_score: int | None = 30
        elif student_specific_title and individual_applicant:
            student_relevance = "DIRECT"
            student_score = 90 if student_specific_eligibility else 80
        elif student_specific_title:
            student_relevance = "POTENTIALLY_DIRECT"
            student_score = 55
        elif researcher_title and individual_applicant:
            student_relevance = "EARLY_CAREER_RESEARCH"
            student_score = 70
        elif individual_applicant:
            student_relevance = "INDIVIDUAL_RELEVANT"
            student_score = 45
        elif organization_applicant:
            student_relevance = "INSTITUTIONAL"
            student_score = 10
        else:
            student_relevance = "UNKNOWN"
            student_score = None

        individual_allowed = _has_any(_INDIVIDUAL_ALLOWED, eligibility)
        individual_restricted = _has_any(_INDIVIDUAL_RESTRICTED, eligibility)
        international_individual_eligibility = _status(
            individual_allowed,
            individual_restricted,
        )

        organization_allowed = _ORGANIZATION_ALLOWED.search(eligibility) is not None
        organization_restricted = _ORGANIZATION_RESTRICTED.search(eligibility) is not None
        us_based_organization = _US_BASED_ORGANIZATION.search(eligibility) is not None
        if organization_allowed and organization_restricted:
            international_organization_eligibility = "CONFLICTING_SIGNALS"
        elif organization_allowed:
            international_organization_eligibility = "EXPLICITLY_ALLOWED"
        elif organization_restricted:
            international_organization_eligibility = "EXPLICITLY_RESTRICTED"
        elif us_based_organization:
            international_organization_eligibility = "US_BASED_ORGANIZATION_REQUIRED"
        else:
            international_organization_eligibility = "NOT_STATED"

        foreign_components_match = _FOREIGN_COMPONENTS_ALLOWED.search(eligibility)
        foreign_components_allowed = True if foreign_components_match else None

        if _FULL_FUNDING.search(full_text):
            funding_coverage = "FULLY_FUNDED_EXPLICIT"
        elif _PARTIAL_FUNDING.search(full_text):
            funding_coverage = "PARTIAL_FUNDING_EXPLICIT"
        elif metadata.get("cost_sharing") is True:
            funding_coverage = "COST_SHARING_REQUIRED"
        elif _text(metadata.get("award_floor")) or _text(metadata.get("award_ceiling")):
            funding_coverage = "AWARD_AMOUNT_PUBLISHED"
        elif metadata.get("cost_sharing") is False:
            funding_coverage = "NO_COST_SHARING_REPORTED"
        else:
            funding_coverage = "NOT_SPECIFIED"

        if (
            applicant_types
            and eligibility
            and (
                not applicant_types_are_generic
                or has_explicit_applicant_list
                or explicit_individual_submission
            )
        ):
            confidence = "HIGH"
        elif applicant_types or eligibility:
            confidence = "MEDIUM"
        else:
            confidence = "LOW"

        evidence: list[ClassificationEvidence] = []
        if is_partner_employment_offer:
            evidence.append(
                ClassificationEvidence(
                    field="collection",
                    explanation=(
                        "Le connecteur source explicitement autorisé a publié cette fiche "
                        "dans une collection d'offres d'emploi."
                    ),
                )
            )
        elif is_learning_course:
            evidence.append(
                ClassificationEvidence(
                    field="collection",
                    explanation=(
                        "La fiche provient du catalogue officiel de cours edX ; elle est "
                        "classée comme ressource d'apprentissage, sans présumer de son "
                        "éligibilité géographique ni de son coût."
                    ),
                )
            )
        elif is_tender:
            evidence.append(
                ClassificationEvidence(
                    field="collection",
                    explanation=(
                        "Le connecteur officiel de marchés publics fournit des avis d'appel "
                        "d'offres ; la fiche est classée comme marché public sans inférer "
                        "l'éligibilité des soumissionnaires depuis le pays de l'acheteur."
                    ),
                )
            )
        elif collection == "funding_calls":
            evidence.append(
                ClassificationEvidence(
                    field="collection",
                    explanation=(
                        "Le connecteur autorisé fournit des appels de financement ; "
                        "la fiche est classée dans cette collection sans présumer "
                        "l'éligibilité ni le statut du délai."
                    ),
                )
            )
        if source_category:
            evidence.append(
                ClassificationEvidence(
                    field="source_category",
                    explanation=(
                        "La catégorie principale est une étiquette de classement publiée par "
                        "Opportunities for Africans ; elle ne constitue pas une vérification "
                        "des critères d'éligibilité de l'organisateur."
                    ),
                )
            )
        if applicant_types_are_generic and (
            has_explicit_applicant_list or explicit_individual_submission
        ):
            evidence.append(
                ClassificationEvidence(
                    field="eligibility_text",
                    explanation=(
                        "Le texte indique que la candidature doit être déposée par l'individu."
                        if explicit_individual_submission
                        else "Le texte d'éligibilité précise les demandeurs autorisés ; "
                        f"public classé : {target_audience.lower().replace('_', ' ')}."
                    ),
                )
            )
        elif applicant_types:
            evidence.append(
                ClassificationEvidence(
                    field="applicant_types",
                    explanation=(
                        f"La source liste {len(applicant_types)} type(s) de demandeurs ; "
                        f"public classé : {target_audience.lower().replace('_', ' ')}."
                    ),
                )
            )
        elif explicit_individual_submission:
            evidence.append(
                ClassificationEvidence(
                    field="eligibility_text",
                    explanation="Le texte indique que la demande doit être déposée par l'individu.",
                )
            )
        if student_specific_title:
            evidence.append(
                ClassificationEvidence(
                    field="title",
                    explanation=(
                        "Le titre contient un terme explicite lié aux étudiants, bourses ou stages."
                    ),
                )
            )
        elif researcher_title:
            evidence.append(
                ClassificationEvidence(
                    field="title",
                    explanation=(
                        "Le titre contient un terme lié aux fellowships ou à la recherche "
                        "en début de carrière."
                    ),
                )
            )
        if individual_allowed:
            evidence.append(
                ClassificationEvidence(
                    field="eligibility_text",
                    explanation=(
                        "Le texte mentionne explicitement l'éligibilité ou la candidature "
                        "de personnes internationales."
                    ),
                )
            )
        if individual_restricted:
            evidence.append(
                ClassificationEvidence(
                    field="eligibility_text",
                    explanation=(
                        "Le texte contient une exigence explicite de citoyenneté ou de "
                        "résidence permanente américaine."
                    ),
                )
            )
        if organization_restricted:
            evidence.append(
                ClassificationEvidence(
                    field="eligibility_text",
                    explanation=(
                        "Le texte exclut explicitement les organisations étrangères ou "
                        "non américaines."
                    ),
                )
            )
        if organization_allowed:
            evidence.append(
                ClassificationEvidence(
                    field="eligibility_text",
                    explanation=(
                        "Le texte autorise explicitement des organisations étrangères ou "
                        "internationales."
                    ),
                )
            )
        if us_based_organization:
            evidence.append(
                ClassificationEvidence(
                    field="eligibility_text",
                    explanation=(
                        "Le texte associe des catégories d'organisations à une localisation "
                        "ou accréditation aux États-Unis."
                    ),
                )
            )
        if foreign_components_allowed:
            evidence.append(
                ClassificationEvidence(
                    field="eligibility_text",
                    explanation=(
                        "La source autorise certaines composantes étrangères ; cela ne "
                        "signifie pas "
                        "qu'une organisation étrangère peut déposer une demande."
                    ),
                )
            )
        if metadata.get("cost_sharing") is True:
            evidence.append(
                ClassificationEvidence(
                    field="cost_sharing",
                    explanation="La source indique qu'un partage des coûts est requis.",
                )
            )
        elif metadata.get("cost_sharing") is False:
            evidence.append(
                ClassificationEvidence(
                    field="cost_sharing",
                    explanation=(
                        "La source indique qu'aucun partage des coûts n'est requis dans "
                        "ce champ ; cela ne prouve pas un financement intégral."
                    ),
                )
            )
        if _text(metadata.get("award_floor")) or _text(metadata.get("award_ceiling")):
            evidence.append(
                ClassificationEvidence(
                    field="award_floor/award_ceiling",
                    explanation="La source publie un montant plancher et/ou plafond indicatif.",
                )
            )

        return OpportunityClassification(
            classifier_version=cls.VERSION,
            opportunity_type=opportunity_type,
            target_audience=target_audience,
            audience_segments=tuple(dict.fromkeys(segments)),
            student_relevance=student_relevance,
            student_relevance_score=student_score,
            international_individual_eligibility=international_individual_eligibility,
            international_organization_eligibility=international_organization_eligibility,
            foreign_components_allowed=foreign_components_allowed,
            funding_coverage=funding_coverage,
            confidence=confidence,
            evidence=tuple(evidence),
        )


__all__ = ["OpportunityRelevancePolicy"]
