"""Configuration tests for externally governed search providers."""

from uuid import UUID

import pytest

from opportunity_agent.configuration.sections.web_search import WebSearchSettings

SOURCE_ID = "01a29233-74a7-7608-9f93-3483853fa4d5"


def test_tavily_search_settings_support_a_free_keyless_setup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "SOURCE_SEARCH_TAVILY",
        f'{{"source_id":"{SOURCE_ID}","allow_keyless":true,"max_results":8}}',
    )
    settings = WebSearchSettings(_env_file=None)
    assert settings.tavily is not None
    assert settings.tavily.source_id == UUID(SOURCE_ID)
    assert settings.tavily.api_key is None
    assert settings.tavily.allow_keyless is True
    registry = settings.create_registry()
    assert len(registry.source_ids) == 1
    assert str(registry.source_ids[0]) == SOURCE_ID


def test_tavily_api_key_is_loaded_as_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "SOURCE_SEARCH_TAVILY",
        f'{{"source_id":"{SOURCE_ID}","api_key":"tvly-configured-secret"}}',
    )
    settings = WebSearchSettings(_env_file=None)
    assert settings.tavily is not None
    assert "tvly-configured-secret" not in repr(settings.tavily)
    assert settings.tavily.api_key is not None
    assert settings.tavily.api_key.get_secret_value() == "tvly-configured-secret"


def test_disabling_keyless_requires_an_api_key() -> None:
    with pytest.raises(ValueError, match="API key is required"):
        from opportunity_agent.configuration.sections.web_search import (
            TavilySearchProviderSettings,
        )

        TavilySearchProviderSettings(source_id=UUID(SOURCE_ID), allow_keyless=False)


def test_x_recent_search_settings_load_bearer_token_as_secret(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "SOURCE_SEARCH_X_RECENT",
        f'{{"source_id":"{SOURCE_ID}","bearer_token":"x-configured-secret","max_results":10}}',
    )
    settings = WebSearchSettings(_env_file=None)
    assert settings.x_recent is not None
    assert settings.x_recent.source_id == UUID(SOURCE_ID)
    assert "x-configured-secret" not in repr(settings.x_recent)
    assert settings.x_recent.bearer_token.get_secret_value() == "x-configured-secret"
    registry = settings.create_registry()
    assert len(registry.source_ids) == 1
    assert str(registry.source_ids[0]) == SOURCE_ID


def test_x_recent_search_settings_reject_empty_token_and_below_minimum() -> None:
    from opportunity_agent.configuration.sections.web_search import (
        XRecentSearchProviderSettings,
    )

    with pytest.raises(ValueError, match="bearer token"):
        XRecentSearchProviderSettings(
            source_id=UUID(SOURCE_ID),
            bearer_token=" ",
        )
    with pytest.raises(ValueError):
        XRecentSearchProviderSettings(
            source_id=UUID(SOURCE_ID),
            bearer_token="configured",
            max_results=5,
        )
