"""Privacy-bounded projection of official funding observations for Akin."""

import re

_CURRENCY_AMOUNT = re.compile(
    r"(?:(?P<currency_before>USD|EUR|GBP|XOF|FCFA|CFA|CAD|AUD|CHF|JPY|CNY|NGN|GHS|KES|ZAR)\s*)?"
    r"(?P<symbol>€|£|¥|\$)?\s*"
    r"(?P<amount>(?:\d{1,3}(?:[ ,]\d{3})+|\d+)(?:[.,]\d{1,2})?)"
    r"\s*(?P<currency_after>USD|EUR|GBP|XOF|FCFA|CFA|CAD|AUD|CHF|JPY|CNY|NGN|GHS|KES|ZAR)?\b",
    re.IGNORECASE,
)
_PERIOD = re.compile(
    r"\b(per\s+month|monthly|per\s+year|annually|annual|per\s+week|weekly|"
    r"per\s+day|daily|par\s+mois|mensuel(?:le|s)?|par\s+an|annuel(?:le)?|"
    r"par\s+semaine|hebdomadaire|par\s+jour|quotidien(?:ne)?)\b",
    re.IGNORECASE,
)
_NEGATION_PREFIX = re.compile(
    r"\b(?:no|not(?!\s+only)|without|does not|doesn't|is not|isn't|never|"
    r"aucun(?:e)?|sans|non|ne)\b",
    re.IGNORECASE,
)
_NEGATION_SUFFIX = re.compile(
    r"\b(?:not covered|not provided|not included|excluded|unavailable|"
    r"non couvert(?:e|s)?|non pris(?:e)? en charge|pas pris(?:e)? en charge|"
    r"à la charge du candidat|a la charge du candidat|reste à la charge)\b",
    re.IGNORECASE,
)
_COST_OR_FEE = re.compile(
    r"\b(?:application fee|registration fee|processing fee|fee to apply|"
    r"applicant must pay|applicants must pay|candidate must pay|payable by applicants|"
    r"self[- ]funded|out of pocket|application cost|registration cost|deposit|"
    r"frais? d'inscription|frais? de dossier|frais? de candidature|"
    r"frais? de participation|frais? de traitement|frais? à payer|frais? a payer|"
    r"candidat(?:e)? doit payer|à payer par le candidat|a payer par le candidat|"
    r"à la charge du candidat|a la charge du candidat|contribution obligatoire)\b",
    re.IGNORECASE,
)


def _clause_context(text: str, start: int, end: int) -> str:
    """Return only the punctuation/conjunction-delimited clause around a match."""
    conjunction = r"\b(?:but|and|however|mais|et|cependant|toutefois)\b"
    prefix = text[max(0, start - 100) : start]
    suffix = text[end : min(len(text), end + 100)]
    before = re.split(rf"[;,.]|{conjunction}", prefix, flags=re.I)[-1]
    after = re.split(rf"[;,.]|{conjunction}", suffix, flags=re.I)[0]
    return f"{before} {text[start:end]} {after}"


def _signal_is_negated(text: str, start: int, end: int) -> bool:
    """Check negation within the same short clause, not across distinct benefits."""
    prefix = text[max(0, start - 48) : start]
    suffix = text[end : min(len(text), end + 48)]
    conjunction = r"\b(?:but|and|however|mais|et|cependant|toutefois)\b"
    prefix_clause = re.split(rf"[;,.]|{conjunction}", prefix, flags=re.I)[-1]
    suffix_clause = re.split(rf"[;,.]|{conjunction}", suffix, flags=re.I)[0]
    return bool(_NEGATION_PREFIX.search(prefix_clause) or _NEGATION_SUFFIX.search(suffix_clause))


def compact_funding_fact_value(value: str) -> str | None:
    """Return normalized amounts/benefit signals, never a source-language paragraph.

    Only currency-qualified amounts and a fixed vocabulary of funding benefits
    are returned. Unsupported prose is omitted, not truncated or paraphrased.
    """
    clean = " ".join(value.split())
    if not clean:
        return None

    parts: list[str] = []
    money = None
    for candidate in _CURRENCY_AMOUNT.finditer(clean):
        has_currency = bool(
            candidate.group("currency_before")
            or candidate.group("currency_after")
            or candidate.group("symbol")
        )
        if not has_currency or _signal_is_negated(clean, candidate.start(), candidate.end()):
            continue
        if _COST_OR_FEE.search(_clause_context(clean, candidate.start(), candidate.end())):
            continue
        money = candidate
        break
    if money is not None:
        currency = (
            money.group("currency_before") or money.group("currency_after") or ""
        ).upper() or {"€": "EUR", "£": "GBP", "¥": "JPY", "$": "$"}.get(money.group("symbol"))
        amount = money.group("amount").replace(" ", ",")
        normalized = f"{currency} {amount}"
        period = _PERIOD.search(clean)
        if period:
            period_value = period.group(1).lower()
            period_label = (
                "month"
                if period_value in {"per month", "monthly"}
                else "year"
                if period_value in {"per year", "annually", "annual"}
                else "week"
                if period_value in {"per week", "weekly"}
                else "day"
                if period_value in {"per day", "daily", "par jour", "quotidien", "quotidienne"}
                else "month"
                if period_value in {"par mois", "mensuel", "mensuelle", "mensuels"}
                else "year"
                if period_value in {"par an", "annuel", "annuelle"}
                else "week"
                if period_value in {"par semaine", "hebdomadaire"}
                else "day"
            )
            normalized += f" / {period_label}"
        parts.append(normalized)

    positive_signals = (
        (
            "full funding stated",
            re.compile(
                r"\b(?:fully funded|fully-financed|fully financed|full funding|"
                r"entièrement financé(?:e|s)?|financement intégral|"
                r"prise en charge complète|bourse complète)\b",
                re.I,
            ),
        ),
        (
            "partial funding stated",
            re.compile(
                r"\b(?:partially funded|partial funding|partial scholarship|"
                r"financement partiel|partiellement financé(?:e|s)?|bourse partielle)\b",
                re.I,
            ),
        ),
        (
            "tuition support stated",
            re.compile(
                r"\b(?:full tuition|tuition covered|tuition coverage|"
                r"tuition waiver|tuition support|frais de scolarité pris en charge|"
                r"frais de scolarité couverts|droits d'inscription couverts|"
                r"exonération des frais de scolarité)\b",
                re.I,
            ),
        ),
        (
            "stipend support stated",
            re.compile(
                r"\b(?:stipend|living allowance|monthly allowance|allocation mensuelle|"
                r"allocation de subsistance|indemnité mensuelle|indemnité de vie|"
                r"bourse mensuelle|per diem)\b",
                re.I,
            ),
        ),
        (
            "travel support stated",
            re.compile(
                r"\b(?:travel support|travel costs covered|airfare|flight ticket|"
                r"frais de voyage pris en charge|billet d'avion|transport pris en charge|"
                r"frais de transport couverts)\b",
                re.I,
            ),
        ),
        (
            "accommodation support stated",
            re.compile(
                r"\b(?:accommodation provided|accommodation covered|"
                r"housing provided|housing allowance|hébergement pris en charge|"
                r"logement fourni|logement pris en charge)\b",
                re.I,
            ),
        ),
        (
            "insurance support stated",
            re.compile(
                r"\b(?:health insurance|medical insurance|assurance maladie prise en charge|"
                r"assurance santé fournie|assurance sante fournie)\b",
                re.I,
            ),
        ),
    )
    for label, pattern in positive_signals:
        match = pattern.search(clean)
        if not match or _signal_is_negated(clean, match.start(), match.end()):
            continue
        if label not in parts:
            parts.append(label)

    return "; ".join(parts)[:180] or None


__all__ = ["compact_funding_fact_value"]
