"""Unit tests for Job History archive cutoff and destination safeguards."""

import argparse
from datetime import UTC, datetime
from pathlib import Path

import pytest

from opportunity_agent.maintenance.job_history_archive import (
    _archive_root,
    parse_cutoff,
)
from opportunity_agent.maintenance.job_history_purge import _validate_source_database_url
from opportunity_agent.maintenance.job_history_purge import build_parser as build_purge_parser
from opportunity_agent.maintenance.job_history_restore import validate_restore_database_url


def test_parse_cutoff_requires_explicit_offset_and_normalizes_to_utc() -> None:
    parsed = parse_cutoff("2026-12-30T10:00:00+01:00")

    assert parsed == datetime(2026, 12, 30, 9, 0, tzinfo=UTC)
    with pytest.raises(argparse.ArgumentTypeError, match="UTC offset"):
        parse_cutoff("2026-12-30T10:00:00")


def test_archive_root_rejects_repository_paths(tmp_path: Path) -> None:
    repository = Path(__file__).resolve().parents[4]

    with pytest.raises(ValueError, match="outside the Git repository"):
        _archive_root(repository)
    with pytest.raises(ValueError, match="outside the Git repository"):
        _archive_root(repository / "Backups")


def test_archive_root_creates_private_destination(tmp_path: Path) -> None:
    archive_root = _archive_root(tmp_path)

    assert archive_root.is_dir()
    assert archive_root.stat().st_mode & 0o777 == 0o700


def test_restore_database_url_requires_dedicated_restore_database() -> None:
    valid = validate_restore_database_url(
        "postgresql://restore:secret@localhost:5432/eventlink_restore_test"
    )
    assert valid.startswith("postgresql+psycopg://")
    assert valid.endswith("/eventlink_restore_test")

    with pytest.raises(ValueError, match="must end"):
        validate_restore_database_url(
            "postgresql://restore:secret@localhost:5432/eventlink_production"
        )
    with pytest.raises(ValueError, match="PostgreSQL"):
        validate_restore_database_url("sqlite:///eventlink_restore_test.db")


def test_purge_source_url_rejects_restore_targets_and_non_postgres() -> None:
    valid = _validate_source_database_url(
        "postgresql://source:secret@localhost:5432/eventlink_stage_c_test"
    )
    assert valid.startswith("postgresql+psycopg://")
    with pytest.raises(ValueError, match="cannot be a restore"):
        _validate_source_database_url(
            "postgresql://source:secret@localhost:5432/eventlink_restore_test"
        )
    with pytest.raises(ValueError, match="PostgreSQL"):
        _validate_source_database_url("sqlite:///eventlink_test.db")


def test_purge_cli_requires_explicit_apply_and_confirmation_flags() -> None:
    parser = build_purge_parser()
    preview = parser.parse_args(["/tmp/archive"])
    assert preview.apply is False
    assert preview.confirm_purge is False
    apply = parser.parse_args(
        ["/tmp/archive", "--apply", "--confirm-purge", "--operator", "test-operator"]
    )
    assert apply.apply is True
    assert apply.confirm_purge is True
    assert apply.operator == "test-operator"
