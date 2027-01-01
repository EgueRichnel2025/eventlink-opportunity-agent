"""Tests for compact, privacy-bounded financial facts returned to Akin."""

import pytest

from opportunity_agent.api.policies.akin_funding_fact_projection import (
    compact_funding_fact_value,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (
            "USD 5,000.50 per month for selected fellows",
            "USD 5,000.50 / month",
        ),
        ("5 000 FCFA per week", "FCFA 5,000 / week"),
        ("€1,500 annually", "EUR 1,500 / year"),
        (
            "Full tuition and a monthly living stipend",
            "tuition support stated; stipend support stated",
        ),
        (
            "Fully funded, including travel support and accommodation provided",
            "full funding stated; travel support stated; accommodation support stated",
        ),
        (
            "Not fully funded but a monthly stipend is provided",
            "stipend support stated",
        ),
        (
            "Financement intégral, allocation mensuelle de 5 000 FCFA par mois",
            "FCFA 5,000 / month; full funding stated; stipend support stated",
        ),
        (
            "Frais de voyage non pris en charge, mais allocation mensuelle de 500 000 FCFA",
            "FCFA 500,000 / month; stipend support stated",
        ),
        ("Frais de dossier : 100 EUR", None),
        ("Aucun financement n'est prévu pour ce programme", None),
        ("Les candidats paient des frais d'inscription de 350 USD", None),
        ("Tuition is not covered and no stipend is offered", None),
        ("Not funded, no travel support and no accommodation", None),
        ("A competitive opportunity for outstanding researchers", None),
        ("", None),
    ],
)
def test_compact_funding_fact_value(value: str, expected: str | None) -> None:
    assert compact_funding_fact_value(value) == expected


def test_projection_does_not_return_unrecognized_source_prose() -> None:
    source_phrase = (
        "Successful fellows receive a comprehensive package designed to support "
        "their participation in the programme."
    )
    assert compact_funding_fact_value(source_phrase) is None


def test_projection_skips_applicant_fees_and_keeps_later_award_amount() -> None:
    value = "Frais de dossier : 100 EUR. Allocation : 1 500 EUR par mois."
    assert compact_funding_fact_value(value) == "EUR 1,500 / month"


def test_projection_recognizes_french_tuition_travel_accommodation_and_insurance() -> None:
    value = (
        "Frais de scolarité pris en charge ; billet d'avion ; logement fourni ; "
        "assurance santé fournie."
    )
    assert compact_funding_fact_value(value) == (
        "tuition support stated; travel support stated; "
        "accommodation support stated; insurance support stated"
    )
