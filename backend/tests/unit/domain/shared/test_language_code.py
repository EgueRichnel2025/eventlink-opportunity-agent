"""Tests for normalized BCP 47 language tags."""

import pytest

from opportunity_agent.domain.shared.errors import InvalidValueObject
from opportunity_agent.domain.shared.value_objects.language_code import LanguageCode


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("fr", "fr"), ("FR-bj", "fr-BJ"), ("zh-hans-cn", "zh-Hans-CN"), ("en_US", "en-US")],
)
def test_language_code_is_normalized(raw: str, expected: str) -> None:
    assert str(LanguageCode(raw)) == expected


@pytest.mark.parametrize("raw", ["", "1n", "fr--BJ", "en-u", "en-x", "en-abc-abc"])
def test_invalid_language_code_is_rejected(raw: str) -> None:
    with pytest.raises(InvalidValueObject):
        LanguageCode(raw)


def test_unicode_locale_normalizes_extensions_and_private_use() -> None:
    assert str(LanguageCode("EN-u-CA-gregory")) == "en-u-ca-gregory"
    assert str(LanguageCode("en-x-private")) == "en-x-private"


def test_duplicate_extensions_and_variants_are_rejected() -> None:
    with pytest.raises(InvalidValueObject):
        LanguageCode("en-u-ca-u-nu")
    with pytest.raises(InvalidValueObject):
        LanguageCode("en-abcde-abcde")
    with pytest.raises(InvalidValueObject):
        LanguageCode("en-123456789")
