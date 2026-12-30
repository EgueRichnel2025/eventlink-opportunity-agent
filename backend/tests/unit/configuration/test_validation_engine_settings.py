"""Tests for the fail-closed, category-scoped Validation Engine rollout settings."""

import pytest
from pydantic import ValidationError

from opportunity_agent.configuration import ValidationEngineRolloutSettings


def test_validation_engine_rollout_is_disabled_by_default() -> None:
    settings = ValidationEngineRolloutSettings()

    assert settings.enforced_categories == ""
    assert settings.enforced_category_keys == frozenset()
    assert settings.context_key == "general"
    assert settings.enforces("scholarship") is False


def test_validation_engine_rollout_normalizes_explicit_category_allowlist() -> None:
    settings = ValidationEngineRolloutSettings(
        enforced_categories=" SCHOLARSHIP, internship, scholarship ",
        context_key=" General ",
    )

    assert settings.enforced_categories == "scholarship,internship"
    assert settings.enforced_category_keys == frozenset({"scholarship", "internship"})
    assert settings.context_key == "general"
    assert settings.enforces("SCHOLARSHIP") is True
    assert settings.enforces("fellowship") is False


@pytest.mark.parametrize(
    "categories",
    ["unknown", "hackathon", "all", "any", "*"],
)
def test_validation_engine_rollout_rejects_unknown_or_global_categories(
    categories: str,
) -> None:
    with pytest.raises(ValidationError):
        ValidationEngineRolloutSettings(enforced_categories=categories)


def test_validation_engine_rollout_rejects_blank_context() -> None:
    with pytest.raises(ValidationError, match="context key must not be blank"):
        ValidationEngineRolloutSettings(context_key="  ")
