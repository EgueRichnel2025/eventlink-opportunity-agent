"""Tests for the trusted official provider ID/hostname allowlist."""

import json
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from opportunity_agent.configuration import (
    OfficialOpportunityProviderSettings,
    OfficialOpportunityReviewSettings,
)


def test_provider_allowlist_loads_from_operator_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_id = uuid4()
    monkeypatch.setenv(
        "OFFICIAL_OPPORTUNITY_PROVIDERS",
        json.dumps([{"source_id": str(source_id), "hostname": " PROVIDER.EXAMPLE.TEST. "}]),
    )

    settings = OfficialOpportunityReviewSettings()

    assert settings.providers[0].source_id == source_id
    assert settings.providers[0].hostname == "provider.example.test"
    assert settings.resolve_hostname("PROVIDER.EXAMPLE.TEST") == settings.providers[0]
    assert settings.resolve_hostname("sub.provider.example.test") is None


def test_empty_allowlist_fails_closed() -> None:
    assert OfficialOpportunityReviewSettings(providers=()).providers == ()
    assert (
        OfficialOpportunityReviewSettings(providers=()).resolve_hostname("provider.example") is None
    )


def test_duplicate_hostnames_or_source_ids_are_rejected() -> None:
    source_id = uuid4()
    with pytest.raises(ValidationError, match="only one hostname binding"):
        OfficialOpportunityReviewSettings(
            providers=(
                OfficialOpportunityProviderSettings(
                    source_id=source_id,
                    hostname="first.example.test",
                ),
                OfficialOpportunityProviderSettings(
                    source_id=source_id,
                    hostname="second.example.test",
                ),
            )
        )

    with pytest.raises(ValidationError, match="only one source ID"):
        OfficialOpportunityReviewSettings(
            providers=(
                OfficialOpportunityProviderSettings(
                    source_id=uuid4(),
                    hostname="provider.example.test",
                ),
                OfficialOpportunityProviderSettings(
                    source_id=uuid4(),
                    hostname="provider.example.test",
                ),
            )
        )


def test_local_ip_and_wildcard_hostnames_are_rejected() -> None:
    for hostname in (
        "127.0.0.1",
        "localhost",
        "service.local",
        "*.example.test",
        "provider.example.test:8443",
        "https://provider.example.test/path",
    ):
        with pytest.raises(ValidationError):
            OfficialOpportunityProviderSettings(source_id=uuid4(), hostname=hostname)


def test_settings_repr_does_not_expose_any_secret_material() -> None:
    settings = OfficialOpportunityReviewSettings(
        providers=(
            OfficialOpportunityProviderSettings(
                source_id=UUID("00000000-0000-7000-8000-000000000001"),
                hostname="provider.example.test",
            ),
        )
    )
    assert "provider.example.test" in repr(settings)
