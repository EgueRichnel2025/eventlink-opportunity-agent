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
    r"\b(per\s+month|monthly|per\s+year|annually|annual|per\s+week|weekly|per\s+day|daily)\b",
    re.IGNORECASE,
)
_NEGATION_PREFIX = re.compile(
    r"\b(?:no|not(?!\s+only)|without|does not|doesn't|is not|isn't|never)\b",
    re.IGNORECASE,
)
_NEGATION_SUFFIX = re.compile(
    r"\b(?:not covered|not provided|not included|excluded|unavailable)\b",
    re.IGNORECASE,
)


def _signal_is_negated(text: str, start: int, end: int) -> bool:
    """Check negation within the same short clause, not across distinct benefits."""
    prefix = text[max(0, start - 48) : start]
    suffix = text[end : min(len(text), end + 48)]
    prefix_clause = re.split(r"[;,.]|\b(?:but|and|however)\b", prefix, flags=re.I)[-1]
    suffix_clause = re.split(r"[;,.]|\b(?:but|and|however)\b", suffix, flags=re.I)[0]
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
    money = _CURRENCY_AMOUNT.search(clean)
    if money and (
        money.group("currency_before") or money.group("currency_after") or money.group("symbol")
    ):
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
            )
            normalized += f" / {period_label}"
        parts.append(normalized)

    positive_signals = (
        (
            "full funding stated",
            re.compile(
                r"\b(?:fully funded|fully-financed|fully financed|full funding)\b",
                re.I,
            ),
        ),
        (
            "partial funding stated",
            re.compile(r"\b(?:partially funded|partial funding|partial scholarship)\b", re.I),
        ),
        (
            "tuition support stated",
            re.compile(
                r"\b(?:full tuition|tuition covered|tuition coverage|"
                r"tuition waiver|tuition support)\b",
                re.I,
            ),
        ),
        (
            "stipend support stated",
            re.compile(r"\b(?:stipend|living allowance|monthly allowance)\b", re.I),
        ),
        (
            "travel support stated",
            re.compile(
                r"\b(?:travel support|travel costs covered|airfare|flight ticket)\b",
                re.I,
            ),
        ),
        (
            "accommodation support stated",
            re.compile(
                r"\b(?:accommodation provided|accommodation covered|"
                r"housing provided|housing allowance)\b",
                re.I,
            ),
        ),
        (
            "insurance support stated",
            re.compile(r"\b(?:health insurance|medical insurance)\b", re.I),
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
