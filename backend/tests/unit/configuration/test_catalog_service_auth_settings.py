"""Configuration tests for optional catalog service-to-service authentication."""

import pytest
from pydantic import SecretStr, ValidationError

from opportunity_agent.configuration import OpportunityCatalogServiceAuthSettings


def test_catalog_service_token_is_disabled_by_default() -> None:
    settings = OpportunityCatalogServiceAuthSettings()

    assert settings.is_configured is False
    assert settings.service_token is None


def test_catalog_service_token_accepts_a_high_entropy_ascii_value() -> None:
    token = "0123456789abcdef" * 3
    settings = OpportunityCatalogServiceAuthSettings(service_token=SecretStr(token))

    assert settings.is_configured is True
    assert isinstance(settings.service_token, SecretStr)
    assert settings.service_token.get_secret_value() == token
    assert "0123456789abcdef" not in str(settings.service_token)


@pytest.mark.parametrize(
    "token",
    [
        "too-short",
        "a" * 513,
        "contains whitespace " + "a" * 32,
        "non-ascii-" + "é" * 32,
    ],
)
def test_catalog_service_token_rejects_weak_or_header_unsafe_values(token: str) -> None:
    with pytest.raises(ValidationError):
        OpportunityCatalogServiceAuthSettings(service_token=SecretStr(token))


def test_catalog_service_token_reads_its_environment_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = "service-" + "0123456789abcdef" * 3
    monkeypatch.setenv("OPPORTUNITY_CATALOG_SERVICE_TOKEN", token)

    settings = OpportunityCatalogServiceAuthSettings()

    assert settings.is_configured is True
    assert settings.service_token is not None
    assert settings.service_token.get_secret_value() == token


def test_empty_catalog_service_environment_value_disables_authentication(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPPORTUNITY_CATALOG_SERVICE_TOKEN", "")

    settings = OpportunityCatalogServiceAuthSettings()

    assert settings.is_configured is False
