"""Tests for broker, worker database and periodic source automation settings."""

import pytest
from pydantic import ValidationError

from opportunity_agent.configuration import (
    MessagingSettings,
    SourceAutomationSettings,
    WorkerRuntimeSettings,
)


def test_missing_rabbitmq_url_fails_closed() -> None:
    settings = MessagingSettings(url=None)

    assert settings.is_configured is False
    with pytest.raises(RuntimeError, match="RABBITMQ_URL"):
        settings.require_url()


def test_rabbitmq_url_is_validated_and_masked() -> None:
    settings = MessagingSettings(url="amqps://worker:secret@rabbit.example.test:5671/vhost")

    assert settings.require_url() == "amqps://worker:secret@rabbit.example.test:5671/vhost"
    assert "secret" not in repr(settings)


def test_rabbitmq_rejects_non_amqp_scheme_and_fragments() -> None:
    with pytest.raises(ValidationError):
        MessagingSettings(url="https://rabbit.example.test")
    with pytest.raises(ValidationError):
        MessagingSettings(url="amqp://rabbit.example.test/#fragment")


def test_worker_database_settings_require_postgres_and_mask_credentials() -> None:
    missing = WorkerRuntimeSettings(database_url=None)
    assert missing.is_configured is False
    with pytest.raises(RuntimeError, match="EVENTLINK_DATABASE_URL"):
        missing.require_database_url()

    settings = WorkerRuntimeSettings(
        database_url="postgresql+psycopg://worker:secret@db.example.test/eventlink",
        database_pool_size=4,
        database_max_overflow=1,
    )
    assert settings.is_configured is True
    assert settings.create_pool_settings().pool_size == 4
    assert settings.create_pool_settings().max_overflow == 1
    assert "secret" not in repr(settings)


def test_worker_database_rejects_non_postgres_driver() -> None:
    with pytest.raises(ValidationError, match="PostgreSQL Psycopg"):
        WorkerRuntimeSettings(database_url="sqlite+aiosqlite:///eventlink.db")


def test_source_automation_defaults_are_bounded_and_explicit() -> None:
    settings = SourceAutomationSettings()

    assert settings.health_interval_seconds == 3600
    assert settings.discovery_interval_seconds == 1800
    assert settings.initial_discovery_delay_seconds == 60
    assert settings.discovery_purpose == "opportunity_discovery"
    assert settings.discovery_limit == 25
    assert settings.match_resolution_interval_seconds is None
    assert settings.match_resolution_limit == 50
    assert settings.match_resolution_acquisition_interval_seconds is None
    assert settings.match_resolution_acquisition_limit == 10


def test_source_automation_rejects_invalid_intervals_and_wildcard_purpose() -> None:
    with pytest.raises(ValidationError):
        SourceAutomationSettings(health_interval_seconds=1)
    with pytest.raises(ValidationError):
        SourceAutomationSettings(discovery_interval_seconds=86401)
    with pytest.raises(ValidationError):
        SourceAutomationSettings(discovery_purpose="*")


def test_match_resolution_schedule_settings_are_opt_in_and_bounded() -> None:
    settings = SourceAutomationSettings(
        match_resolution_interval_seconds=600,
        match_resolution_limit=20,
    )

    assert settings.match_resolution_interval_seconds == 600
    assert settings.match_resolution_limit == 20

    with pytest.raises(ValidationError):
        SourceAutomationSettings(match_resolution_interval_seconds=30)
    with pytest.raises(ValidationError):
        SourceAutomationSettings(match_resolution_interval_seconds=86401)
    with pytest.raises(ValidationError):
        SourceAutomationSettings(match_resolution_limit=101)


def test_match_resolution_acquisition_settings_are_opt_in_and_bounded() -> None:
    settings = SourceAutomationSettings(
        match_resolution_acquisition_interval_seconds=900,
        match_resolution_acquisition_limit=8,
    )

    assert settings.match_resolution_acquisition_interval_seconds == 900
    assert settings.match_resolution_acquisition_limit == 8

    with pytest.raises(ValidationError):
        SourceAutomationSettings(match_resolution_acquisition_interval_seconds=30)
    with pytest.raises(ValidationError):
        SourceAutomationSettings(match_resolution_acquisition_interval_seconds=86401)
    with pytest.raises(ValidationError):
        SourceAutomationSettings(match_resolution_acquisition_limit=101)
