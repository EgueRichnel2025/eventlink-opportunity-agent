"""Explicit, archive- and restore-verified Job History purge.

Preview is the default. Applying requires both isolated restore evidence and an
explicit confirmation flag. This command never purges records outside its archive.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from opportunity_agent.maintenance.job_history_archive import (
    job_history_row_data,
    verify_job_history_archive,
)
from opportunity_agent.maintenance.job_history_restore import (
    read_verified_job_history_records,
    validate_restore_database_url,
)
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.models.job_history import (
    JobExecutionEventModel,
    JobRunModel,
)

_TERMINAL_STATUSES = {"succeeded", "partially_succeeded", "failed", "cancelled", "expired"}
_RETENTION = timedelta(days=90)


def _validate_source_database_url(database_url: str) -> str:
    """Require PostgreSQL/Psycopg and reject a restore-only target as source."""
    try:
        url = make_url(database_url)
    except Exception as error:
        raise ValueError("Purge source database URL is invalid.") from error
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise ValueError("Purge source must use PostgreSQL with Psycopg 3.")
    if (url.database or "").endswith(("_restore", "_restore_test")):
        raise ValueError("Purge source cannot be a restore database.")
    return url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)


def _same_records(
    models: Sequence[JobRunModel] | Sequence[JobExecutionEventModel],
    records: Sequence[dict[str, object]],
    *,
    key: str,
) -> bool:
    expected = {str(record[key]): record for record in records}
    actual = {str(getattr(model, key)): job_history_row_data(model) for model in models}
    return actual == expected


async def _verify_database_copy(
    *,
    session_factory: async_sessionmaker[AsyncSession],
    run_records: list[dict[str, object]],
    event_records: list[dict[str, object]],
) -> None:
    """Require exact row-for-row agreement between a database and verified archive."""
    job_ids = [UUID(str(record["job_id"])) for record in run_records]
    async with session_factory() as session:
        runs = list(
            (
                await session.scalars(select(JobRunModel).where(JobRunModel.job_id.in_(job_ids)))
            ).all()
        )
        events = list(
            (
                await session.scalars(
                    select(JobExecutionEventModel).where(JobExecutionEventModel.job_id.in_(job_ids))
                )
            ).all()
        )
        if len(runs) != len(run_records) or not _same_records(runs, run_records, key="job_id"):
            raise RuntimeError("Database JobRun rows do not exactly match the verified archive.")
        if len(events) != len(event_records) or not _same_records(
            events, event_records, key="event_id"
        ):
            raise RuntimeError("Database event rows do not exactly match the verified archive.")


async def _preflight_source(
    *,
    session_factory: async_sessionmaker[AsyncSession],
    run_records: list[dict[str, object]],
    event_records: list[dict[str, object]],
) -> None:
    """Check age, terminal state, complete timelines and parent/child closure."""
    job_ids = {UUID(str(record["job_id"])) for record in run_records}
    now = datetime.now(UTC)
    for record in run_records:
        if record.get("status") not in _TERMINAL_STATUSES:
            raise RuntimeError("Archive includes a non-terminal job.")
        finished_at = datetime.fromisoformat(str(record["finished_at"]))
        if finished_at.tzinfo is None or finished_at > now - _RETENTION:
            raise RuntimeError("Archive includes a job younger than the 90-day retention period.")
    async with session_factory() as session:
        relevant_runs = list(
            (
                await session.scalars(
                    select(JobRunModel).where(
                        JobRunModel.job_id.in_(job_ids)
                        | JobRunModel.parent_job_id.in_(job_ids)
                        | JobRunModel.job_id.in_(
                            [
                                UUID(str(record["parent_job_id"]))
                                for record in run_records
                                if record.get("parent_job_id") is not None
                            ]
                        )
                    )
                )
            ).all()
        )
        selected = {row.job_id: row for row in relevant_runs if row.job_id in job_ids}
        if len(selected) != len(job_ids):
            raise RuntimeError("One or more archived source jobs no longer exist.")
        for row in relevant_runs:
            if row.parent_job_id in job_ids and row.job_id not in job_ids:
                raise RuntimeError("Archive omits a child job linked to a selected parent.")
            if row.job_id in job_ids and row.parent_job_id is not None:
                parent = next(
                    (item for item in relevant_runs if item.job_id == row.parent_job_id), None
                )
                if parent is None:
                    raise RuntimeError("Source contains a missing parent job.")
                if parent.status not in _TERMINAL_STATUSES:
                    raise RuntimeError("A selected job has an active parent.")
            if row.job_id in job_ids and row.status not in _TERMINAL_STATUSES:
                raise RuntimeError("A selected job is no longer terminal.")

        events = list(
            (
                await session.scalars(
                    select(JobExecutionEventModel).where(JobExecutionEventModel.job_id.in_(job_ids))
                )
            ).all()
        )
        expected_sequences: dict[UUID, list[int]] = {job_id: [] for job_id in job_ids}
        for event in events:
            expected_sequences[event.job_id].append(event.sequence)
        for row in selected.values():
            sequences = sorted(expected_sequences[row.job_id])
            if sequences != list(range(1, row.last_event_sequence + 1)):
                raise RuntimeError("Source Job History event sequence is incomplete.")
        if len(events) != len(event_records):
            raise RuntimeError("Source event count changed since the archive was created.")


async def purge_job_history_archive(
    *,
    source_session_factory: async_sessionmaker[AsyncSession],
    restore_session_factory: async_sessionmaker[AsyncSession],
    archive_dir: Path,
    operator_label: str,
    restore_database_name: str,
) -> dict[str, object]:
    """Verify both database copies, then invoke the atomic PostgreSQL purge function."""
    verified = verify_job_history_archive(archive_dir)
    run_records, event_records = read_verified_job_history_records(archive_dir)
    if not run_records:
        raise RuntimeError("Empty archives cannot be used for a purge.")
    await _verify_database_copy(
        session_factory=restore_session_factory,
        run_records=run_records,
        event_records=event_records,
    )
    await _verify_database_copy(
        session_factory=source_session_factory,
        run_records=run_records,
        event_records=event_records,
    )
    await _preflight_source(
        session_factory=source_session_factory,
        run_records=run_records,
        event_records=event_records,
    )

    job_ids = [UUID(str(record["job_id"])) for record in run_records]
    if (
        not restore_database_name.endswith(("_restore", "_restore_test"))
        or not restore_database_name.strip()
    ):
        raise ValueError("Restore database name must end in '_restore' or '_restore_test'.")
    purge_batch_id = uuid4()
    verified_at = datetime.now(UTC)
    async with source_session_factory() as session, session.begin():
        result = await session.execute(
            text(
                """
                SELECT purged_job_count, purged_event_count
                FROM public.purge_job_history_batch(
                    :batch_id, :archive_sha256, :restore_database_name,
                    :operator_label, :restore_verified_at, :job_ids,
                    :expected_job_count, :expected_event_count
                )
                """
            ),
            {
                "batch_id": purge_batch_id,
                "archive_sha256": str(verified["archive_sha256"]),
                "restore_database_name": restore_database_name,
                "operator_label": operator_label,
                "restore_verified_at": verified_at,
                "job_ids": job_ids,
                "expected_job_count": len(run_records),
                "expected_event_count": len(event_records),
            },
        )
        counts = result.one()
    return {
        "purge_batch_id": str(purge_batch_id),
        "archive_sha256": verified["archive_sha256"],
        "purged_job_count": counts.purged_job_count,
        "purged_event_count": counts.purged_event_count,
        "restore_verification": "exact database row comparison completed",
        "source_verification": "exact database row comparison and retention checks completed",
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the purge CLI with a non-mutating default."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_dir", type=Path, help="Verified Job History archive directory.")
    parser.add_argument(
        "--operator", help="Human operator label recorded in immutable purge audit."
    )
    parser.add_argument(
        "--apply", action="store_true", help="Execute the controlled database purge."
    )
    parser.add_argument(
        "--confirm-purge",
        action="store_true",
        help="Required explicit acknowledgement for irreversible source-row deletion.",
    )
    return parser


async def _run_from_environment(archive_dir: Path, operator_label: str) -> dict[str, object]:
    source_raw = os.environ.get("EVENTLINK_PURGE_DATABASE_URL")
    restore_raw = os.environ.get("EVENTLINK_RESTORE_DATABASE_URL")
    if not source_raw or not restore_raw:
        raise RuntimeError(
            "EVENTLINK_PURGE_DATABASE_URL and EVENTLINK_RESTORE_DATABASE_URL are required."
        )
    source_url = _validate_source_database_url(source_raw)
    restore_url = validate_restore_database_url(restore_raw)
    if make_url(source_url).database == make_url(restore_url).database:
        raise RuntimeError("Purge source and restore database must be different databases.")
    source_engine = create_postgres_async_engine(source_url)
    restore_engine = create_postgres_async_engine(restore_url)
    try:
        return await purge_job_history_archive(
            source_session_factory=create_async_session_factory(source_engine),
            restore_session_factory=create_async_session_factory(restore_engine),
            archive_dir=archive_dir,
            operator_label=operator_label,
            restore_database_name=make_url(restore_url).database or "",
        )
    finally:
        await source_engine.dispose()
        await restore_engine.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    """Preview by default; apply only with two explicit flags and both DB URLs."""
    args = build_parser().parse_args(argv)
    verified = verify_job_history_archive(args.archive_dir)
    if not args.apply:
        print(
            json.dumps(
                {
                    "apply": False,
                    "verified_archive": verified,
                    "message": "Preview only. No database rows were changed.",
                    "required_for_apply": [
                        "--apply",
                        "--confirm-purge",
                        "--operator",
                        "EVENTLINK_PURGE_DATABASE_URL",
                        "EVENTLINK_RESTORE_DATABASE_URL",
                    ],
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0
    if not args.confirm_purge:
        raise SystemExit("--confirm-purge is required with --apply.")
    if not args.operator or not args.operator.strip():
        raise SystemExit("--operator is required with --apply.")
    result = asyncio.run(_run_from_environment(args.archive_dir, args.operator.strip()))
    print(json.dumps({"apply": True, **result}, indent=2, sort_keys=True))
    return 0


__all__ = ["build_parser", "main", "purge_job_history_archive"]

if __name__ == "__main__":
    raise SystemExit(main())
