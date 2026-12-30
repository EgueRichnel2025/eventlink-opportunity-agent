"""Conservative semantic checks for scholarship applicant scope."""

import re
from typing import cast

from opportunity_agent.domain.assertions.entities.extracted_assertion import (
    FieldAssertionAssessment,
)
from opportunity_agent.domain.assertions.value_objects.assertion_status import AssertionStatus


class ScholarshipApplicantScopePolicy:
    """Prevent generic scholarship applicant labels from implying individual eligibility.

    The policy is deliberately lexical and conservative. It accepts explicit individual
    applicant categories. Any other or unrecognized category requires eligibility text that
    explicitly connects individuals/students with applying. Beneficiary-only references do not
    qualify.
    """

    VERSION = "scholarship-applicant-scope-v6"
    APPLICANT_TYPES_FIELD = "eligibility.applicant_types"
    ELIGIBILITY_DESCRIPTION_FIELD = "eligibility.description"

    _INDIVIDUAL_PATTERN = re.compile(
        r"\b(?:individuals?(?!\s+(?:institutions?|organizations?|organisations?|companies|agencies|entities))|"
        r"persons?|people|personne|personnes(?:\s+physiques)?|applicants?|candidates?|"
        r"candidat(?:e)?s?|ressortissants?|students?|undergraduates?|"
        r"postgraduates?|graduate students?|doctoral students?|phd candidates?|"
        r"scholars?|boursiers?|"
        r"étudiants?|candidats individuels|chercheurs individuels)\b",
        re.IGNORECASE,
    )
    _INSTITUTION_PATTERN = re.compile(
        r"\b(?:institutions?|universit(?:y|ies)|colleges?|schools?|"
        r"organizations?|organisations?|nonprofits?|non-profit organizations?|"
        r"government agencies|public agencies|companies|corporations?|"
        r"établissements|organisations|universités|entreprises|organismes?|"
        r"ong|associations?)\b",
        re.IGNORECASE,
    )
    _WHO_MAY_SUBMIT_SECTION_PATTERN = re.compile(
        r"\bWho\s+May\s+Submit(?:\s+Proposals?)?\s*:\s*(?P<section>.*?)"
        r"(?=\*?\s*Who\s+May\s+(?:Serve|Be|Act)\b|\Z)",
        re.IGNORECASE | re.DOTALL,
    )
    _STRUCTURED_APPLICANT_SECTION_HEADER_PATTERN = re.compile(
        r"^\s*(?:\*{1,3}|#{1,6})?\s*(?:eligible\s+applicants?|eligible\s+applicant\s+types|"
        r"who\s+(?:can|may)\s+apply|candidates?\s+(?:eligible|admissibles?)|"
        r"candidats?\s+(?:admissibles|éligibles)|demandeurs?\s+(?:admissibles|éligibles)|"
        r"qui\s+peut\s+(?:postuler|candidater|déposer|deposer|soumettre|présenter|presenter)"
        r"(?:\s+(?:une|un|des)\s+(?:demande|candidature|dossier|proposition|propositions))?)"
        r"\s*[:?]\s*",
        re.IGNORECASE | re.MULTILINE,
    )
    _STRUCTURED_APPLICANT_SECTION_BOUNDARY_PATTERN = re.compile(
        r"^\s*(?:\*{1,3}|#{1,6})\s*(?:who\s+(?:may\s+serve|can\s+serve|may\s+be)|"
        r"how\s+to\s+apply|application\s+process|eligibility\s+criteria|"
        r"comment\s+(?:postuler|candidater|déposer)|conditions?\s+d['’]?éligibilité|"
        r"modalités\s+de\s+candidature)\b",
        re.IGNORECASE | re.MULTILINE,
    )
    _SUBMISSION_ONLY_LIST_PATTERN = re.compile(
        r"\bproposals?\s+may\s+only\s+be\s+submitted\s+by\s+"
        r"(?:the\s+)?following\s*:",
        re.IGNORECASE,
    )
    _NEGATION_PATTERN = re.compile(
        r"\b(?:not|never|cannot|can't|unable|ineligible|prohibited|excluded|forbidden|"
        r"aren't|isn't|wasn't|weren't|ne|pas|aucun|aucune|interdit|interdite|"
        r"exclu|exclue)\b",
        re.IGNORECASE,
    )
    _NEGATIVE_INDIVIDUAL_APPLICATION_PATTERN = re.compile(
        r"\b(?:not eligible(?: to apply)?|ineligible(?: to apply)?|cannot apply|"
        r"can't apply|may not apply|must not apply|not allowed(?: to apply)?|"
        r"not permitted(?: to apply)?|excluded from applying|prohibited from applying|"
        r"ne peuvent pas (?:postuler|candidater)|ne sont pas (?:admissibles|autorises|"
        r"autorisés) (?:a|à) (?:postuler|candidater))\b",
        re.IGNORECASE,
    )
    _INSTITUTION_ATTRIBUTIVE_SUFFIX = re.compile(
        r"^\s+(?:students?|scholars?|graduates?|researchers?|applicants?|fellows?|trainees?)\b",
        re.IGNORECASE,
    )
    _PREPOSITIONAL_INSTITUTION_PREFIX = re.compile(
        r"\b(?:in|at|from|within|of|for|by|to|dans|à|de|des|du|au|aux|par|pour)\s+"
        r"(?:(?:a|an|the|les?|un|une|des?|du|la|l')\s+)?"
        r"(?:[a-zà-ÿ-]+\s+){0,4}$",
        re.IGNORECASE,
    )
    _APPLICATION_ACTION_PATTERN = re.compile(
        r"\b(?:may apply|can apply|are eligible to apply|is eligible to apply|"
        r"must apply|should apply|may submit|can submit|must submit|"
        r"are invited to submit|is invited to submit|may also apply|can also apply|"
        r"must also apply|"
        r"should also apply|may also submit|can also submit|apply|eligible applicants?|"
        r"applicants? must|applicants? may|applicants? can|submit an application|"
        r"submit applications|"
        r"file an application|peuvent postuler|peuvent candidater|"
        r"peuvent soumettre leur candidature|peuvent soumettre leur dossier|"
        r"peuvent faire acte de candidature|peuvent faire une demande|"
        r"peuvent présenter leur candidature|peuvent deposer|peuvent déposer|"
        r"déposent|deposent|présentent|presentent|transmettent|"
        r"sont invités? à (?:déposer|deposer|soumettre)|sont invitees? a déposer|"
        r"peuvent transmettre leur dossier|peuvent également postuler|"
        r"peuvent également candidater|peuvent également déposer|"
        r"peuvent aussi postuler|peuvent aussi candidater|peuvent aussi déposer|"
        r"doivent candidater|doivent déposer)\b",
        re.IGNORECASE,
    )

    @classmethod
    def review_reason(
        cls,
        *,
        applicant_types: FieldAssertionAssessment | None,
        eligibility_description: FieldAssertionAssessment | None,
    ) -> str | None:
        """Return a stable review reason when direct applicant scope is not established."""
        if (
            applicant_types is None
            or applicant_types.status is not AssertionStatus.EXPLICIT
            or not applicant_types.assertions
        ):
            # Generic evidence validation already handles missing and inferred critical data.
            return None

        applicant_values = tuple(
            value
            for assertion in applicant_types.assertions
            for value in cls._strings(assertion.value)
        )
        applicant_text = " ".join(applicant_values)
        has_individual_type = cls._INDIVIDUAL_PATTERN.search(applicant_text) is not None
        has_institution_type = cls._has_institution_applicant_type(applicant_text)

        description_values: tuple[str, ...] = ()
        if (
            eligibility_description is not None
            and eligibility_description.status is AssertionStatus.EXPLICIT
        ):
            description_values = tuple(
                value
                for assertion in eligibility_description.assertions
                for value in cls._strings(assertion.value)
            )
        description = " ".join(description_values)
        who_may_submit_individuals, who_may_submit_institutions = (
            cls._who_may_submit_applicant_scope(description)
        )
        structured_individuals, structured_institutions = cls._structured_applicant_section_scope(
            description
        )
        listed_individual_applicants = who_may_submit_individuals or structured_individuals
        listed_institutional_applicants = who_may_submit_institutions or structured_institutions
        individual_applicant_language = (
            listed_individual_applicants or cls._explicit_individual_applicant_language(description)
        )
        institutional_applicant_language = (
            listed_institutional_applicants
            or cls._explicit_institution_applicant_language(description)
        )

        if has_individual_type and has_institution_type:
            return "scholarship_applicant_scope_conflicting_evidence"

        if has_individual_type:
            if (
                cls._explicit_individual_exclusion_language(description)
                or institutional_applicant_language
            ):
                return "scholarship_applicant_scope_conflicting_evidence"
            return None

        if has_institution_type:
            if individual_applicant_language:
                return "scholarship_applicant_scope_conflicting_evidence"
            return "scholarship_applicant_scope_institutional_only"

        if individual_applicant_language and institutional_applicant_language:
            return "scholarship_applicant_scope_conflicting_evidence"
        if individual_applicant_language:
            return None
        if institutional_applicant_language:
            return "scholarship_applicant_scope_institutional_only"
        return "scholarship_applicant_scope_unresolved"

    @staticmethod
    def _strings(value: object) -> tuple[str, ...]:
        if isinstance(value, str):
            return (value,)
        if type(value) is tuple:
            items = cast(tuple[object, ...], value)
            return tuple(item for item in items if isinstance(item, str))
        return ()

    @classmethod
    def _has_institution_applicant_type(cls, text: str) -> bool:
        """Ignore institution names used as affiliation/location in an individual type."""
        for institution_match in cls._INSTITUTION_PATTERN.finditer(text):
            prefix = text[max(0, institution_match.start() - 60) : institution_match.start()]
            suffix = text[institution_match.end() :]
            if (
                cls._PREPOSITIONAL_INSTITUTION_PREFIX.search(prefix) is not None
                or cls._INSTITUTION_ATTRIBUTIVE_SUFFIX.search(suffix) is not None
            ):
                continue
            return True
        return False

    @classmethod
    def _structured_applicant_section_scope(cls, text: str) -> tuple[bool, bool]:
        """Classify applicant classes only inside an explicitly titled applicant section."""
        has_individual_applicants = False
        has_institutional_applicants = False
        for heading_match in cls._STRUCTURED_APPLICANT_SECTION_HEADER_PATTERN.finditer(text):
            boundary_match = cls._STRUCTURED_APPLICANT_SECTION_BOUNDARY_PATTERN.search(
                text,
                heading_match.end(),
            )
            end = boundary_match.start() if boundary_match is not None else len(text)
            section = text[heading_match.end() : end]
            has_individual_applicants = has_individual_applicants or (
                cls._INDIVIDUAL_PATTERN.search(section) is not None
            )
            institution_matches = tuple(cls._INSTITUTION_PATTERN.finditer(section))
            institutional_applicant_found = False
            for institution_match in institution_matches:
                prefix = section[max(0, institution_match.start() - 60) : institution_match.start()]
                suffix = section[institution_match.end() :]
                if (
                    cls._PREPOSITIONAL_INSTITUTION_PREFIX.search(prefix) is not None
                    or cls._INSTITUTION_ATTRIBUTIVE_SUFFIX.search(suffix) is not None
                ):
                    continue
                institutional_applicant_found = True
                break
            has_institutional_applicants = (
                has_institutional_applicants or institutional_applicant_found
            )
        return has_individual_applicants, has_institutional_applicants

    @classmethod
    def _who_may_submit_applicant_scope(cls, text: str) -> tuple[bool, bool]:
        """Aggregate every explicit submitter list, excluding later PI/personnel sections."""
        has_individual_applicants = False
        has_institutional_applicants = False
        for section_match in cls._WHO_MAY_SUBMIT_SECTION_PATTERN.finditer(text):
            section = section_match.group("section")
            list_match = cls._SUBMISSION_ONLY_LIST_PATTERN.search(section)
            if list_match is None:
                continue
            applicant_list = section[list_match.end() :]
            has_individual_applicants = has_individual_applicants or (
                cls._INDIVIDUAL_PATTERN.search(applicant_list) is not None
            )
            has_institutional_applicants = has_institutional_applicants or (
                cls._INSTITUTION_PATTERN.search(applicant_list) is not None
            )
        return has_individual_applicants, has_institutional_applicants

    @classmethod
    def _explicit_individual_exclusion_language(cls, text: str) -> bool:
        normalized_text = " ".join(text.split())
        for subject_match in cls._INDIVIDUAL_PATTERN.finditer(normalized_text):
            for exclusion_match in cls._NEGATIVE_INDIVIDUAL_APPLICATION_PATTERN.finditer(
                normalized_text,
                subject_match.end(),
            ):
                bridge = normalized_text[subject_match.end() : exclusion_match.start()]
                has_clause_boundary = re.search(
                    r"[,;.!?]|\b(?:and|or|but|while|whereas|et|ou|mais)\b",
                    bridge,
                    re.IGNORECASE,
                )
                if len(bridge) <= 120 and has_clause_boundary is None:
                    return True
        return False

    @classmethod
    def _explicit_individual_applicant_language(cls, text: str) -> bool:
        return cls._explicit_applicant_language(text, cls._INDIVIDUAL_PATTERN)

    @classmethod
    def _explicit_institution_applicant_language(cls, text: str) -> bool:
        return cls._explicit_applicant_language(text, cls._INSTITUTION_PATTERN)

    @classmethod
    def _explicit_applicant_language(cls, text: str, subject_pattern: re.Pattern[str]) -> bool:
        normalized_text = " ".join(text.split())
        if not normalized_text:
            return False
        for subject_match in subject_pattern.finditer(normalized_text):
            prefix = normalized_text[max(0, subject_match.start() - 60) : subject_match.start()]
            suffix = normalized_text[subject_match.end() :]
            if subject_pattern is cls._INSTITUTION_PATTERN and (
                cls._PREPOSITIONAL_INSTITUTION_PREFIX.search(prefix) is not None
                or cls._INSTITUTION_ATTRIBUTIVE_SUFFIX.search(suffix) is not None
            ):
                continue
            for action_match in cls._APPLICATION_ACTION_PATTERN.finditer(
                normalized_text,
                subject_match.end(),
            ):
                bridge = normalized_text[subject_match.end() : action_match.start()]
                has_clause_boundary = re.search(
                    r"[,;.!?]|\b(?:and|or|but|while|whereas|et|ou|mais)\b",
                    bridge,
                    re.IGNORECASE,
                )
                is_negated = cls._NEGATION_PATTERN.search(bridge) is not None
                if len(bridge) <= 120 and has_clause_boundary is None and not is_negated:
                    return True

        eligible_applicants = re.compile(
            rf"\beligible applicants?\s+(?:are|include|must be|may be|can be)\s+"
            rf"{subject_pattern.pattern}",
            re.IGNORECASE,
        )
        return eligible_applicants.search(normalized_text) is not None


__all__ = ["ScholarshipApplicantScopePolicy"]
