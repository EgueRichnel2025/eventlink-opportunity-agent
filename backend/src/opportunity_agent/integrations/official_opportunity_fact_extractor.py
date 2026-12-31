"""Extract explicit, attributed facts from an inspected provider page.

Extracted fields are observations, not certifications of organizer ownership,
applicant eligibility, funding availability, or the opportunity as a whole.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime

from opportunity_agent.domain.assertions import AssertionStatus
from opportunity_agent.domain.official_verification.entities import (
    OfficialPageFact,
    OfficialPageFactAssessment,
    OfficialPageSnapshot,
)
from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.source_items.value_objects.source_identity import (
    canonicalize_http_url,
)
from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
)

_ANALYZER_VERSION = "official-provider-labelled-facts-v3"
_FIELD_PATHS = (
    "opportunity.organizer",
    "application.opening_date",
    "application.deadline",
    "application.url",
    "eligibility.countries",
    "eligibility.description",
    "opportunity.study_level",
    "funding.description",
    "opportunity.location",
    "opportunity.duration",
    "opportunity.description",
    "opportunity.program_start_date",
    "opportunity.program_end_date",
    "opportunity.cohort_dates",
    "opportunity.dates",
    "eligibility.age",
    "application.requirements",
    "contact.details",
)
_SPACE = re.compile(r"\s+")
_DATE_TOKEN = re.compile(
    r"\b(?:"
    r"\d{4}-\d{2}-\d{2}|"
    r"\d{1,2}(?:er|e)?\s+(?:January|February|March|April|May|June|July|August|September|"
    r"October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|"
    r"Janvier|Février|Fevrier|Mars|Avril|Mai|Juin|Juillet|Août|Aout|Septembre|"
    r"Octobre|Novembre|Décembre|Decembre)"
    r"\s+\d{4}|"
    r"(?:January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|"
    r"Janvier|Février|Fevrier|Mars|Avril|Mai|Juin|Juillet|Août|Aout|Septembre|"
    r"Octobre|Novembre|Décembre|Decembre)"
    r"\s+\d{1,2},?\s+\d{4})\b",
    re.IGNORECASE,
)
_DEADLINE_LABEL = re.compile(
    r"\b(?:(?:application\s+deadline|deadline|date\s+limite(?:\s+de\s+candidature)?|"
    r"cl[oô]ture\s+des\s+candidatures|fin\s+des\s+(?:candidatures|inscriptions))"
    r"\s*[:\-–]\s*|applications?\s+close(?:s)?\s+(?:on\s+)?|apply\s+by\s+|"
    r"les\s+candidatures\s+(?:prennent\s+fin|sont\s+cl[oô]tur[eé]es)\s+(?:le\s+)?|"
    r"candidatures\s+jusqu['’]au\s+|postuler\s+avant\s+(?:le\s+)?)"
    r"(?P<value>[^.!?\n]{1,160})",
    re.IGNORECASE,
)
_ORGANIZER_BY = re.compile(
    r"\b(?:(?:organized|organised|hosted)\s+by\s+(?P<value>[^.!?\n]{2,160})|"
    r"organis[eé]\s+par\s*[:\-–]?\s*(?P<value_fr>[^.!?\n]{2,160}))",
    re.IGNORECASE,
)
_LABELS: dict[str, tuple[str, ...]] = {
    "opportunity.organizer": ("organizer", "organiser", "organisateur", "organisatrice"),
    "application.opening_date": (
        "application opening date",
        "applications open",
        "applications open from",
        "application opens",
        "opening date",
        "submission opening date",
        "submission opens",
        "date d'ouverture des candidatures",
        "date d’ouverture des candidatures",
        "ouverture des candidatures",
        "début des candidatures",
        "debut des candidatures",
        "début des inscriptions",
        "debut des inscriptions",
    ),
    "eligibility.countries": (
        "eligible countries",
        "countries eligible",
        "eligible nationalities",
        "pays éligibles",
        "pays admissibles",
        "nationalités admissibles",
    ),
    "eligibility.description": (
        "eligibility",
        "éligibilité",
        "eligibilite",
        "eligible applicants",
        "who can apply",
        "conditions d’admission",
        "conditions d'admission",
        "conditions d’éligibilité",
        "admissibilité",
        "qui peut postuler",
        "public éligible",
    ),
    "opportunity.study_level": (
        "study level",
        "degree level",
        "academic level",
        "education level",
        "niveau d’études",
        "niveau d'etudes",
        "niveau académique",
    ),
    "funding.description": (
        "funding",
        "financial support",
        "benefits",
        "award",
        "stipend",
        "scholarship value",
        "financement",
        "prise en charge",
        "avantages",
        "frais de participation",
        "bourse",
        "montant de la bourse",
    ),
    "opportunity.location": (
        "location",
        "venue",
        "place",
        "lieu",
        "lieu de formation",
        "site de formation",
        "campus",
    ),
    "opportunity.duration": (
        "duration",
        "programme duration",
        "program duration",
        "durée",
        "durée du programme",
        "durée de la formation",
    ),
    "opportunity.description": (
        "program overview",
        "programme détaillé",
        "programme de formation",
        "programme pédagogique",
        "curriculum",
        "course content",
        "training content",
        "contenu du programme",
        "contenu de la formation",
        "contenu pédagogique",
        "description du programme",
    ),
    "opportunity.program_start_date": (
        "programme start date",
        "program start date",
        "course start date",
        "training start date",
        "programme begins",
        "program begins",
        "course begins",
        "training begins",
        "date de début du programme",
        "date de debut du programme",
        "début du programme",
        "debut du programme",
        "date de début de la formation",
        "date de debut de la formation",
        "début de la formation",
        "debut de la formation",
    ),
    "opportunity.program_end_date": (
        "programme end date",
        "program end date",
        "course end date",
        "training end date",
        "programme ends",
        "program ends",
        "course ends",
        "training ends",
        "date de fin du programme",
        "fin du programme",
        "date de fin de la formation",
        "fin de la formation",
    ),
    "opportunity.cohort_dates": (
        "cohort dates",
        "cohort period",
        "cohort calendar",
        "cohort schedule",
        "cohort start and end",
        "dates de cohorte",
        "dates de la cohorte",
        "période de cohorte",
        "periode de cohorte",
        "période de la cohorte",
        "periode de la cohorte",
        "calendrier de la cohorte",
        "début et fin de la cohorte",
        "debut et fin de la cohorte",
    ),
    "opportunity.dates": (
        "programme dates",
        "program dates",
        "event dates",
        "dates du programme",
        "dates de l’événement",
        "dates de l'evenement",
        "calendrier",
        "période",
        "periode",
    ),
    "eligibility.age": (
        "age",
        "age range",
        "minimum age",
        "maximum age",
        "âge",
        "tranche d’âge",
        "tranche d'age",
        "âge requis",
    ),
    "application.requirements": (
        "required documents",
        "documents required",
        "application documents",
        "application requirements",
        "pièces à fournir",
        "pieces a fournir",
        "documents à fournir",
        "documents a fournir",
        "pièces justificatives",
        "dossier de candidature",
    ),
    "contact.details": (
        "contact",
        "contact information",
        "contact details",
        "contact email",
        "email",
        "e-mail",
        "téléphone",
        "telephone",
        "téléphone de contact",
        "telephone de contact",
    ),
}
_APPLICATION_LINK_LABEL = re.compile(
    r"\b(?:apply(?:\s+(?:now|here|online|for))?|"
    r"application(?:\s+(?:portal|form|link))?|"
    r"submit\s+(?:an?\s+)?application|"
    r"start\s+(?:an?\s+)?application|"
    r"postuler|candidater|s'inscrire|s’inscrire|candidature|"
    r"formulaire\s+de\s+candidature|déposer\s+sa\s+candidature|"
    r"deposer\s+sa\s+candidature)\b",
    re.IGNORECASE,
)


def _normalize(value: str) -> str:
    return _SPACE.sub(" ", value).strip()


def _parse_date(value: str) -> date | None:
    normalized = value.strip().lower().replace("1er", "1")
    normalized = "".join(
        character
        for character in unicodedata.normalize("NFKD", normalized)
        if not unicodedata.combining(character)
    )
    french_months = {
        "janvier": "january",
        "fevrier": "february",
        "mars": "march",
        "avril": "april",
        "mai": "may",
        "juin": "june",
        "juillet": "july",
        "aout": "august",
        "septembre": "september",
        "octobre": "october",
        "novembre": "november",
        "decembre": "december",
    }
    for french, english in french_months.items():
        normalized = re.sub(rf"\b{french}\b", english, normalized)
    for pattern in (
        "%Y-%m-%d",
        "%d %B %Y",
        "%d %b %Y",
        "%B %d, %Y",
        "%B %d %Y",
        "%b %d, %Y",
        "%b %d %Y",
    ):
        try:
            return datetime.strptime(normalized, pattern).date()
        except ValueError:
            continue
    return None


def _labelled_segments(text: str, labels: tuple[str, ...]) -> tuple[tuple[str, str], ...]:
    """Read labelled values, including short bullet lists immediately below a label."""
    alternatives = "|".join(re.escape(label) for label in sorted(labels, key=len, reverse=True))
    list_item = r"\n[ \t]*(?:[-•*▪]|\d+[.)])[ \t]*[^\n]{1,240}"
    pattern = re.compile(
        rf"\b(?:{alternatives})[ \t]*[:\-–][ \t]*(?P<value>[^\n]{{0,500}}?)"
        rf"(?P<items>(?:{list_item}){{1,8}})?"
        rf"(?=[\n]|[.!?](?:\s+[A-Z]|$)|$)",
        re.IGNORECASE,
    )
    results: list[tuple[str, str]] = []
    for match in pattern.finditer(text):
        inline_value = _normalize(match.group("value").rstrip(" ,;:-–"))
        raw_items = match.group("items") or ""
        items = [
            _normalize(re.sub(r"^\s*(?:[-•*▪]|\d+[.)])\s*", "", line))
            for line in raw_items.splitlines()
        ]
        items = [item for item in items if item]
        values = [value for value in [inline_value, *items] if value]
        value = _normalize(" ; ".join(values))[:1000]
        if value:
            results.append((value, _normalize(match.group(0))))
    return tuple(results)


class OfficialOpportunityFactExtractor:
    """Extract explicit opportunity, application, eligibility, funding and contact details."""

    analyzer_version = _ANALYZER_VERSION

    def extract(
        self,
        snapshot: OfficialPageSnapshot,
    ) -> tuple[OfficialPageFactAssessment, ...]:
        """Return explicit facts with exact quotations or a field-level missing reason."""
        if snapshot.status_code != 200:
            raise InvalidValueObject("Official-page fact extraction requires HTTP 200.")
        if snapshot.content_type not in {"text/html", "application/xhtml+xml"}:
            raise InvalidValueObject("Official-page fact extraction requires an HTML snapshot.")
        requested_url = OfficialOpportunityPageFetcher.validate_url(snapshot.requested_url)
        source_url = OfficialOpportunityPageFetcher.validate_url(snapshot.final_url)
        if requested_url != source_url:
            raise InvalidValueObject(
                "Official-page facts require an explicitly reviewed final URL."
            )
        if snapshot.fetched_at.tzinfo is None or snapshot.fetched_at.utcoffset() is None:
            raise InvalidValueObject("Official-page snapshot timestamp must be timezone-aware.")

        text = snapshot.visible_text
        facts_by_path: dict[str, list[OfficialPageFact]] = {path: [] for path in _FIELD_PATHS}

        for value, quote in _labelled_segments(text, _LABELS["opportunity.organizer"]):
            facts_by_path["opportunity.organizer"].append(
                self._fact("opportunity.organizer", value, quote, source_url, snapshot, "body_text")
            )
        for match in _ORGANIZER_BY.finditer(text):
            value = _normalize(
                (match.group("value") or match.group("value_fr") or "").rstrip(" ,;:-–")
            )
            if value:
                facts_by_path["opportunity.organizer"].append(
                    self._fact(
                        "opportunity.organizer",
                        value,
                        _normalize(match.group(0)),
                        source_url,
                        snapshot,
                        "body_text",
                    )
                )

        deadline_labels = tuple(_DEADLINE_LABEL.finditer(text))
        deadline_has_unparseable_statement = False
        for match in deadline_labels:
            quote = _normalize(match.group(0))
            date_matches = tuple(_DATE_TOKEN.finditer(match.group("value")))
            parsed_dates = tuple(
                parsed
                for date_match in date_matches
                if (parsed := _parse_date(date_match.group(0))) is not None
            )
            if not parsed_dates or len(parsed_dates) != len(date_matches):
                deadline_has_unparseable_statement = True
                continue
            for parsed in parsed_dates:
                facts_by_path["application.deadline"].append(
                    self._fact(
                        "application.deadline", parsed, quote, source_url, snapshot, "body_text"
                    )
                )
        if deadline_has_unparseable_statement:
            # A second explicit but unparseable deadline statement prevents a single
            # parseable date from being treated as the complete page-level answer.
            facts_by_path["application.deadline"].clear()

        for field_path in (
            "application.opening_date",
            "eligibility.countries",
            "eligibility.description",
            "opportunity.study_level",
            "funding.description",
            "opportunity.location",
            "opportunity.duration",
            "opportunity.description",
            "opportunity.program_start_date",
            "opportunity.program_end_date",
            "opportunity.cohort_dates",
            "opportunity.dates",
            "eligibility.age",
            "application.requirements",
            "contact.details",
        ):
            for value, quote in _labelled_segments(text, _LABELS[field_path]):
                facts_by_path[field_path].append(
                    self._fact(field_path, value, quote, source_url, snapshot, "body_text")
                )

        for label, candidate_url in snapshot.links:
            normalized_label = _normalize(label)
            if not _APPLICATION_LINK_LABEL.search(normalized_label):
                continue
            try:
                application_url = OfficialOpportunityPageFetcher.validate_url(candidate_url)
                application_url = canonicalize_http_url(application_url)
            except InvalidValueObject, ValueError:
                continue
            facts_by_path["application.url"].append(
                self._fact(
                    "application.url",
                    application_url,
                    normalized_label,
                    source_url,
                    snapshot,
                    f"anchor:{normalized_label}",
                )
            )

        assessments: list[OfficialPageFactAssessment] = []
        for field_path in _FIELD_PATHS:
            facts = tuple(facts_by_path[field_path])
            unique_facts: dict[str | date, OfficialPageFact] = {}
            for fact in facts:
                unique_facts.setdefault(fact.value, fact)
            distinct = tuple(unique_facts.values())
            if distinct:
                assessments.append(
                    OfficialPageFactAssessment(
                        field_path=field_path,
                        status=(
                            AssertionStatus.CONFLICTING
                            if len(distinct) > 1
                            else AssertionStatus.EXPLICIT
                        ),
                        facts=distinct,
                    )
                )
            else:
                reason = (
                    "provider_date_unparseable"
                    if field_path == "application.deadline"
                    and deadline_labels
                    and deadline_has_unparseable_statement
                    else "not_explicitly_labelled_on_provider_page"
                )
                assessments.append(
                    OfficialPageFactAssessment(
                        field_path=field_path,
                        status=AssertionStatus.MISSING,
                        reason=reason,
                    )
                )
        return tuple(assessments)

    @staticmethod
    def _fact(
        field_path: str,
        value: str | date,
        quote: str,
        source_url: str,
        snapshot: OfficialPageSnapshot,
        locator: str,
    ) -> OfficialPageFact:
        return OfficialPageFact(
            field_path=field_path,
            value=value,
            quote=quote,
            source_url=source_url,
            observed_at=snapshot.fetched_at,
            locator=locator,
        )
