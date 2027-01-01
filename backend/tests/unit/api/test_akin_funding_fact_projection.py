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
