"""Additively restore a verified Job History archive into a dedicated database.

The restore path inserts only. It never updates or deletes existing rows, and it is
intended for an isolated database whose name ends in ``_restore`` or ``_restore_test``.
"""

from __future__ import annotations

import argparse
import asyncio
import gzip
import json
import os
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import cast
from uuid import UUID

from sqlalchemy import DateTime, Uuid, or_, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.maintenance.job_history_archive import (
    job_history_row_data,
    verify_job_history_archive,
)
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.models.job_history import (
    JobExecutionEventModel,
    JobRunModel,
)


def validate_restore_database_url(database_url: str) -> str:
    """Accept only PostgreSQL database names reserved for isolated restore drills."""
    try:
        url = make_url(database_url)
    except Exception as error:
        raise ValueError("Restore database URL is invalid.") from error
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("Restore target must use PostgreSQL with Psycopg 3.")
    database_name = url.database or ""
    if not database_name.endswith(("_restore", "_restore_test")):
        raise ValueError("Restore target database name must end in '_restore' or '_restore_test'.")
    return url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)


def read_verified_job_history_records(
    archive_dir: Path,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Load the bundle after the public verifier has checked every record and sequence."""
    summary = verify_job_history_archive(archive_dir)
    verified_dir = Path(str(summary["archive_dir"]))
    runs: list[dict[str, object]] = []
    events: list[dict[str, object]] = []
    with gzip.open(verified_dir / "records.jsonl.gz", "rt", encoding="utf-8") as source:
        for line in source:
            entry = cast(dict[str, object], json.loads(line))
            record = cast(dict[str, object], entry["record"])
            if entry["record_type"] == "job_run":
                runs.append(record)
            else:
                events.append(record)
    return runs, events


def _restore_record_values(
    model: type[JobRunModel] | type[JobExecutionEventModel],
    record: dict[str, object],
) -> dict[str, object]:
    """Convert stable JSON UUID/timestamp values to SQLAlchemy column input types."""
    expected_names = {column.name for column in model.__table__.columns}
    if set(record) != expected_names:
        raise RuntimeError("Archive record columns do not match the current Job History schema.")
    values: dict[str, object] = {}
    for column in model.__table__.columns:
        value = record[column.name]
        if value is not None and isinstance(column.type, Uuid):
            value = UUID(str(value))
        elif value is not None and isinstance(column.type, DateTime):
            value = datetime.fromisoformat(str(value))
            if value.tzinfo is None or value.utcoffset() is None:
                raise RuntimeError("Archive contains a timestamp without a UTC offset.")
        values[column.name] = value
    return values


async def restore_job_history_archive(
    *,
    session_factory: async_sessionmaker[AsyncSession],
    archive_dir: Path,
) -> dict[str, object]:
    """Restore a verified archive additively; matching rows are treated as idempotent."""
    run_records, event_records = read_verified_job_history_records(archive_dir)
    run_ids = {UUID(str(record["job_id"])) for record in run_records}
    parent_ids = {
        UUID(str(record["parent_job_id"]))
        for record in run_records
        if record.get("parent_job_id") is not None
    }
    all_required_run_ids = run_ids | parent_ids

    async with session_factory() as session, session.begin():
        existing_runs_result = await session.scalars(
            select(JobRunModel).where(JobRunModel.job_id.in_(all_required_run_ids))
        )
        existing_runs = {row.job_id: row for row in existing_runs_result}
        missing_parent_ids = parent_ids - run_ids - set(existing_runs)
        if missing_parent_ids:
            raise RuntimeError("Restore target is missing parent jobs referenced by the archive.")

        pending: dict[UUID, dict[str, object]] = {}
        existing_job_count = 0
        for record in run_records:
            job_id = UUID(str(record["job_id"]))
            current = existing_runs.get(job_id)
            if current is not None:
                if job_history_row_data(current) != record:
                    raise RuntimeError(
                        "Restore job identifier conflicts with different target data."
                    )
                existing_job_count += 1
            else:
                pending[job_id] = record

        inserted_job_count = 0
        while pending:
            ready: list[UUID] = []
            for job_id, record in pending.items():
                parent_value = record.get("parent_job_id")
                parent_id = UUID(str(parent_value)) if parent_value is not None else None
                if parent_id is None or parent_id in existing_runs:
                    ready.append(job_id)
            if not ready:
                raise RuntimeError("Archive contains a cyclic parent-job relationship.")
            for job_id in ready:
                model = JobRunModel(**_restore_record_values(JobRunModel, pending.pop(job_id)))
                session.add(model)
                existing_runs[job_id] = model
                inserted_job_count += 1
            await session.flush()

        archive_job_ids = list(run_ids)
        archived_event_ids = [UUID(str(record["event_id"])) for record in event_records]
        existing_events_result = await session.scalars(
            select(JobExecutionEventModel).where(
                or_(
                    JobExecutionEventModel.job_id.in_(archive_job_ids),
                    JobExecutionEventModel.event_id.in_(archived_event_ids),
                )
            )
        )
        existing_events = tuple(existing_events_result)
        events_by_id = {event.event_id: event for event in existing_events}
        events_by_sequence = {(event.job_id, event.sequence): event for event in existing_events}
        inserted_event_count = 0
        existing_event_count = 0
        for record in event_records:
            event_id = UUID(str(record["event_id"]))
            job_id = UUID(str(record["job_id"]))
            sequence = int(cast(int, record["sequence"]))
            current_by_id = events_by_id.get(event_id)
            current_by_sequence = events_by_sequence.get((job_id, sequence))
            if current_by_id is not None:
                if job_history_row_data(current_by_id) != record:
                    raise RuntimeError(
                        "Restore event identifier conflicts with different target data."
                    )
                existing_event_count += 1
                continue
            if current_by_sequence is not None:
                raise RuntimeError(
                    "Restore event sequence conflicts with a different target event."
                )
            model = JobExecutionEventModel(**_restore_record_values(JobExecutionEventModel, record))
            session.add(model)
            events_by_id[event_id] = model
            events_by_sequence[(job_id, sequence)] = model
            inserted_event_count += 1

        await session.flush()

    return {
        "archive_dir": str(archive_dir),
        "job_count": len(run_records),
        "event_count": len(event_records),
        "inserted_job_count": inserted_job_count,
        "existing_job_count": existing_job_count,
        "inserted_event_count": inserted_event_count,
        "existing_event_count": existing_event_count,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the explicit restore CLI; writes require --apply and a dedicated target URL."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_dir", type=Path, help="Verified Job History archive directory.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Insert records into EVENTLINK_RESTORE_DATABASE_URL (otherwise verify only).",
    )
    return parser


async def _run_restore_from_environment(archive_dir: Path) -> dict[str, object]:
    raw_url = os.environ.get("EVENTLINK_RESTORE_DATABASE_URL")
    if not raw_url:
        raise RuntimeError("EVENTLINK_RESTORE_DATABASE_URL is required with --apply.")
    database_url = validate_restore_database_url(raw_url)
    engine = create_postgres_async_engine(database_url)
    try:
        return await restore_job_history_archive(
            session_factory=create_async_session_factory(engine),
            archive_dir=archive_dir,
        )
    finally:
        await engine.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    """Verify by default and restore only after an explicit --apply flag."""
    args = build_parser().parse_args(argv)
    if not args.apply:
        summary = verify_job_history_archive(args.archive_dir)
        print(json.dumps({"apply": False, "verified": summary}, indent=2, sort_keys=True))
        return 0
    summary = asyncio.run(_run_restore_from_environment(args.archive_dir))
    print(json.dumps({"apply": True, **summary}, indent=2, sort_keys=True))
    return 0


__all__ = [
    "build_parser",
    "main",
    "read_verified_job_history_records",
    "restore_job_history_archive",
    "validate_restore_database_url",
]

if __name__ == "__main__":
    raise SystemExit(main())
