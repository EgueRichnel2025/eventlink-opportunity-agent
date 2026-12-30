"""Create a verified, copy-only archive of old terminal Job History records.

This command never deletes or mutates PostgreSQL rows. A later purge operation must
remain separate and is blocked by policy until archive restoration has been exercised.
"""

from __future__ import annotations

import argparse
import asyncio
import gzip
import hashlib
import json
import os
import shutil
import stat
import tempfile
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from uuid import UUID

from sqlalchemy import and_, exists, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import aliased

from opportunity_agent.configuration.sections.worker import WorkerRuntimeSettings
from opportunity_agent.persistence.database import (
    create_async_session_factory,
    create_postgres_async_engine,
)
from opportunity_agent.persistence.models.job_history import (
    JobExecutionEventModel,
    JobRunModel,
)

_TERMINAL_STATUSES = ("succeeded", "partially_succeeded", "failed", "cancelled", "expired")
_ARCHIVE_FORMAT = "eventlink.job-history.archive"
_ARCHIVE_FORMAT_VERSION = 1
_REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


def parse_cutoff(value: str) -> datetime:
    """Parse an ISO-8601 cutoff and require an explicit UTC offset."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise argparse.ArgumentTypeError("Cutoff must be a valid ISO-8601 timestamp.") from error
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise argparse.ArgumentTypeError("Cutoff must include a UTC offset, for example Z.")
    return parsed.astimezone(UTC)


def _json_safe(value: Any) -> object:
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Archive refuses a naive timestamp.")
        return value.astimezone(UTC).isoformat()
    if isinstance(value, UUID):
        return str(value)
    if value is None or type(value) in (str, int, float, bool):
        return value
    if isinstance(value, list):
        items = cast(list[object], value)
        return [_json_safe(item) for item in items]
    if isinstance(value, dict):
        items = cast(dict[object, object], value)
        return {str(key): _json_safe(item) for key, item in items.items()}
    raise TypeError(f"Unsupported Job History archive value: {type(value).__name__}")


def job_history_row_data(model: JobRunModel | JobExecutionEventModel) -> dict[str, object]:
    return {
        column.name: _json_safe(getattr(model, column.key)) for column in model.__table__.columns
    }


def _json_line(record_type: str, row: dict[str, object]) -> bytes:
    return (
        json.dumps(
            {"record_type": record_type, "record": row},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        + b"\n"
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _archive_root(output_dir: Path) -> Path:
    requested = output_dir.expanduser().resolve()
    if requested == _REPOSITORY_ROOT or requested.is_relative_to(_REPOSITORY_ROOT):
        raise ValueError("Job History archives must be stored outside the Git repository.")
    requested.mkdir(parents=True, exist_ok=True)
    root = requested / "job-history-archives"
    root.mkdir(mode=0o700, exist_ok=True)
    if root.is_symlink() or stat.S_IMODE(root.stat().st_mode) & 0o077:
        raise PermissionError("Archive directory must be a real directory with mode 0700.")
    return root


def verify_job_history_archive(archive_dir: Path) -> dict[str, object]:
    """Verify archive metadata, checksum, row counts, identities and event sequences."""
    requested_dir = archive_dir.expanduser()
    if requested_dir.is_symlink():
        raise RuntimeError("Archive directory must not be a symbolic link.")
    archive_dir = requested_dir.resolve(strict=True)
    manifest_path = archive_dir / "manifest.json"
    data_path = archive_dir / "records.jsonl.gz"
    if manifest_path.is_symlink() or data_path.is_symlink():
        raise RuntimeError("Archive contains an unexpected symbolic link.")
    if not archive_dir.is_dir() or not manifest_path.is_file() or not data_path.is_file():
        raise RuntimeError("Archive directory is missing required files.")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError("Archive manifest is missing or invalid JSON.") from error
    archive_sha256 = _sha256_file(data_path)
    if (
        manifest.get("archive_format") != _ARCHIVE_FORMAT
        or manifest.get("archive_format_version") != _ARCHIVE_FORMAT_VERSION
        or manifest.get("job_history_schema_version") != 1
        or manifest.get("archive_file") != data_path.name
        or manifest.get("archive_sha256") != archive_sha256
    ):
        raise RuntimeError("Archive manifest or payload failed integrity verification.")

    runs: dict[str, dict[str, object]] = {}
    events_by_job: dict[str, list[dict[str, object]]] = defaultdict(list)
    event_ids: set[str] = set()
    try:
        with gzip.open(data_path, "rt", encoding="utf-8") as source:
            for line_number, line in enumerate(source, start=1):
                raw_entry = json.loads(line)
                if not isinstance(raw_entry, dict):
                    raise ValueError(f"Archive line {line_number} is not an object.")
                entry = cast(dict[str, object], raw_entry)
                record_type = entry.get("record_type")
                raw_record = entry.get("record")
                if not isinstance(raw_record, dict):
                    raise ValueError(f"Archive line {line_number} has no record object.")
                record = cast(dict[str, object], raw_record)
                if record_type == "job_run":
                    job_id = str(UUID(str(record.get("job_id"))))
                    if job_id in runs:
                        raise ValueError("Archive contains a duplicate job identifier.")
                    if record.get("status") not in _TERMINAL_STATUSES:
                        raise ValueError("Archive contains a non-terminal job run.")
                    runs[job_id] = record
                elif record_type == "job_execution_event":
                    event_id = str(UUID(str(record.get("event_id"))))
                    job_id = str(UUID(str(record.get("job_id"))))
                    if event_id in event_ids:
                        raise ValueError("Archive contains a duplicate event identifier.")
                    event_ids.add(event_id)
                    events_by_job[job_id].append(record)
                else:
                    raise ValueError(f"Archive line {line_number} has an unknown record type.")
    except (
        OSError,
        EOFError,
        gzip.BadGzipFile,
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
    ) as error:
        raise RuntimeError("Archive payload is corrupt or contains invalid records.") from error

    if len(runs) != manifest.get("job_count") or len(event_ids) != manifest.get("event_count"):
        raise RuntimeError("Archive manifest counts do not match the payload.")
    job_type_filter = manifest.get("job_type_filter")
    if job_type_filter is not None and any(
        run.get("job_type") != job_type_filter for run in runs.values()
    ):
        raise RuntimeError("Archive contains a job outside its declared type filter.")
    for job_id in events_by_job:
        if job_id not in runs:
            raise RuntimeError("Archive contains events without their parent job run.")
    for job_id, run in runs.items():
        events = events_by_job.get(job_id, [])
        sequences = [event.get("sequence") for event in events]
        last_sequence = run.get("last_event_sequence")
        if (
            type(last_sequence) is not int
            or sequences != list(range(1, last_sequence + 1))
            or len(events) != last_sequence
        ):
            raise RuntimeError("Archive contains an incomplete or unordered job timeline.")
    return {
        "archive_dir": str(archive_dir),
        "archive_sha256": archive_sha256,
        "job_count": len(runs),
        "event_count": len(event_ids),
        "archive_format_version": _ARCHIVE_FORMAT_VERSION,
    }


def _verify_existing_archive(
    archive_dir: Path,
    *,
    archive_sha256: str,
    job_count: int,
    event_count: int,
    job_type_filter: str | None,
) -> None:
    manifest_path = archive_dir / "manifest.json"
    data_path = archive_dir / "records.jsonl.gz"
    if archive_dir.is_symlink() or manifest_path.is_symlink() or data_path.is_symlink():
        raise RuntimeError("An existing archive contains an unexpected symbolic link.")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError("An existing archive directory has no valid manifest.") from error
    if not isinstance(manifest, dict):
        raise RuntimeError("An existing archive manifest must be a JSON object.")
    manifest = cast(dict[str, object], manifest)
    if (
        manifest.get("archive_format") != _ARCHIVE_FORMAT
        or manifest.get("archive_format_version") != _ARCHIVE_FORMAT_VERSION
        or manifest.get("job_history_schema_version") != 1
        or manifest.get("archive_file") != data_path.name
        or manifest.get("archive_sha256") != archive_sha256
        or manifest.get("job_count") != job_count
        or manifest.get("event_count") != event_count
        or manifest.get("job_type_filter") != job_type_filter
        or not data_path.is_file()
        or _sha256_file(data_path) != archive_sha256
    ):
        raise RuntimeError("An existing archive directory failed integrity verification.")


def _write_archive(
    *,
    runs: Sequence[JobRunModel],
    events_by_job: dict[UUID, list[JobExecutionEventModel]],
    cutoff: datetime,
    output_dir: Path,
    job_type_filter: str | None,
) -> dict[str, object]:
    archive_root = _archive_root(output_dir)
    stage_dir: Path | None = Path(tempfile.mkdtemp(prefix=".staging-", dir=archive_root))
    os.chmod(stage_dir, 0o700)
    data_path = stage_dir / "records.jsonl.gz"
    event_count = sum(len(events_by_job[run.job_id]) for run in runs)
    finished_values = [run.finished_at for run in runs]
    if any(value is None for value in finished_values):
        raise RuntimeError("Archive contains a job without a terminal timestamp.")
    finished_times = [value for value in finished_values if value is not None]
    first_finished_at = min(finished_times)
    last_finished_at = max(finished_times)
    next_cursor = {
        "finished_at": last_finished_at.isoformat(),
        "job_id": str(runs[-1].job_id),
    }
    try:
        with data_path.open("xb") as raw:
            os.chmod(data_path, 0o600)
            with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
                for run in runs:
                    compressed.write(_json_line("job_run", job_history_row_data(run)))
                    for event in events_by_job[run.job_id]:
                        compressed.write(
                            _json_line("job_execution_event", job_history_row_data(event))
                        )
            raw.flush()
            os.fsync(raw.fileno())

        archive_sha256 = _sha256_file(data_path)
        generated_at = datetime.now(UTC)
        cutoff_utc = cutoff.astimezone(UTC)
        manifest: dict[str, object] = {
            "archive_format": _ARCHIVE_FORMAT,
            "archive_format_version": _ARCHIVE_FORMAT_VERSION,
            "job_history_schema_version": 1,
            "generated_at": generated_at.isoformat(),
            "cutoff_exclusive": cutoff_utc.isoformat(),
            "job_type_filter": job_type_filter,
            "first_finished_at": first_finished_at.isoformat(),
            "last_finished_at": last_finished_at.isoformat(),
            "resume_after": next_cursor,
            "job_count": len(runs),
            "event_count": event_count,
            "archive_file": data_path.name,
            "archive_sha256": archive_sha256,
        }
        manifest_path = stage_dir / "manifest.json"
        with manifest_path.open("x", encoding="utf-8") as destination:
            os.chmod(manifest_path, 0o600)
            json.dump(manifest, destination, ensure_ascii=False, indent=2, sort_keys=True)
            destination.write("\n")
            destination.flush()
            os.fsync(destination.fileno())
        _fsync_directory(stage_dir)

        cutoff_token = cutoff_utc.strftime("%Y%m%dT%H%M%SZ")
        final_dir = archive_root / f"job-history-{cutoff_token}-{archive_sha256[:16]}"
        if final_dir.exists():
            _verify_existing_archive(
                final_dir,
                archive_sha256=archive_sha256,
                job_count=len(runs),
                event_count=event_count,
                job_type_filter=job_type_filter,
            )
            verify_job_history_archive(final_dir)
            shutil.rmtree(stage_dir)
            stage_dir = None
            return {
                "created": False,
                "archive_dir": str(final_dir),
                "archive_sha256": archive_sha256,
                "job_count": len(runs),
                "event_count": event_count,
                "cutoff_exclusive": cutoff_utc.isoformat(),
                "next_cursor": next_cursor,
            }
        try:
            os.rename(stage_dir, final_dir)
        except FileExistsError:
            _verify_existing_archive(
                final_dir,
                archive_sha256=archive_sha256,
                job_count=len(runs),
                event_count=event_count,
                job_type_filter=job_type_filter,
            )
            verify_job_history_archive(final_dir)
            shutil.rmtree(stage_dir)
            stage_dir = None
            return {
                "created": False,
                "archive_dir": str(final_dir),
                "archive_sha256": archive_sha256,
                "job_count": len(runs),
                "event_count": event_count,
                "cutoff_exclusive": cutoff_utc.isoformat(),
                "next_cursor": next_cursor,
            }
        stage_dir = None
        _fsync_directory(archive_root)
        verify_job_history_archive(final_dir)
        return {
            "created": True,
            "archive_dir": str(final_dir),
            "archive_sha256": archive_sha256,
            "job_count": len(runs),
            "event_count": event_count,
            "cutoff_exclusive": cutoff_utc.isoformat(),
            "next_cursor": next_cursor,
        }
    finally:
        if stage_dir is not None and stage_dir.exists():
            shutil.rmtree(stage_dir)


async def archive_job_history(
    *,
    session_factory: async_sessionmaker[AsyncSession],
    cutoff: datetime,
    output_dir: Path,
    limit: int = 500,
    after_finished_at: datetime | None = None,
    after_job_id: UUID | None = None,
    job_type: str | None = None,
) -> dict[str, object]:
    """Copy a bounded set of old terminal jobs to a verified archive; never purge rows."""
    if cutoff.tzinfo is None or cutoff.utcoffset() is None:
        raise ValueError("Archive cutoff must be timezone-aware.")
    if type(limit) is not int or not 1 <= limit <= 5_000:
        raise ValueError("Archive limit must be between 1 and 5000.")
    if job_type is not None and (not job_type.strip() or len(job_type) > 120):
        raise ValueError("Archive job_type must be non-empty and at most 120 characters.")
    if (after_finished_at is None) != (after_job_id is None):
        raise ValueError("Archive pagination requires both after_finished_at and after_job_id.")
    if after_finished_at is not None and (
        after_finished_at.tzinfo is None or after_finished_at.utcoffset() is None
    ):
        raise ValueError("Archive cursor timestamp must be timezone-aware.")

    child = aliased(JobRunModel)
    parent = aliased(JobRunModel)
    has_active_child = exists(
        select(1)
        .select_from(child)
        .where(
            child.parent_job_id == JobRunModel.job_id,
            child.status.notin_(_TERMINAL_STATUSES),
        )
    )
    has_active_parent = exists(
        select(1)
        .select_from(parent)
        .where(
            parent.job_id == JobRunModel.parent_job_id,
            parent.status.notin_(_TERMINAL_STATUSES),
        )
    )
    statement = select(JobRunModel).where(
        JobRunModel.status.in_(_TERMINAL_STATUSES),
        JobRunModel.finished_at.is_not(None),
        JobRunModel.finished_at < cutoff,
        ~has_active_child,
        ~has_active_parent,
    )
    if job_type is not None:
        statement = statement.where(JobRunModel.job_type == job_type)
    if after_finished_at is not None and after_job_id is not None:
        statement = statement.where(
            or_(
                JobRunModel.finished_at > after_finished_at,
                and_(
                    JobRunModel.finished_at == after_finished_at,
                    JobRunModel.job_id > after_job_id,
                ),
            )
        )
    statement = statement.order_by(JobRunModel.finished_at.asc(), JobRunModel.job_id.asc()).limit(
        limit
    )

    async with session_factory() as session, session.begin():
        await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        runs = tuple((await session.scalars(statement)).all())
        if not runs:
            return {
                "created": False,
                "archive_dir": None,
                "archive_sha256": None,
                "job_count": 0,
                "event_count": 0,
                "cutoff_exclusive": cutoff.astimezone(UTC).isoformat(),
                "next_cursor": None,
            }
        job_ids = [run.job_id for run in runs]
        events = tuple(
            (
                await session.scalars(
                    select(JobExecutionEventModel)
                    .where(JobExecutionEventModel.job_id.in_(job_ids))
                    .order_by(
                        JobExecutionEventModel.job_id.asc(), JobExecutionEventModel.sequence.asc()
                    )
                )
            ).all()
        )

    events_by_job: dict[UUID, list[JobExecutionEventModel]] = defaultdict(list)
    for event in events:
        events_by_job[event.job_id].append(event)
    for run in runs:
        job_events = events_by_job.get(run.job_id, [])
        actual_sequences = [event.sequence for event in job_events]
        expected_sequences = list(range(1, run.last_event_sequence + 1))
        if actual_sequences != expected_sequences:
            raise RuntimeError(
                f"Job {run.job_id} has an incomplete event sequence; archive aborted."
            )

    return _write_archive(
        runs=runs,
        events_by_job=events_by_job,
        cutoff=cutoff,
        output_dir=output_dir,
        job_type_filter=job_type,
    )


def _bounded_limit(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Limit must be an integer.") from error
    if not 1 <= parsed <= 5_000:
        raise argparse.ArgumentTypeError("Limit must be between 1 and 5000.")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    """Build the copy-only archive CLI; PostgreSQL rows are never deleted."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--before", required=True, type=parse_cutoff, help="Exclusive ISO-8601 cutoff."
    )
    parser.add_argument(
        "--output-dir", required=True, type=Path, help="External directory outside the repository."
    )
    parser.add_argument(
        "--limit", type=_bounded_limit, default=500, help="Maximum jobs in one archive (max 5000)."
    )
    parser.add_argument(
        "--after-finished-at",
        type=parse_cutoff,
        help="Resume after this finished_at value (must be paired with --after-job-id).",
    )
    parser.add_argument(
        "--after-job-id",
        type=UUID,
        help="Resume after this job UUID (must be paired with --after-finished-at).",
    )
    parser.add_argument(
        "--job-type",
        help="Optionally restrict the export to one exact Job History type (max 120 chars).",
    )
    return parser


async def _run_from_environment(args: argparse.Namespace) -> dict[str, object]:
    settings = WorkerRuntimeSettings()
    engine = create_postgres_async_engine(
        settings.require_database_url(),
        pool_settings=settings.create_pool_settings(),
    )
    try:
        return await archive_job_history(
            session_factory=create_async_session_factory(engine),
            cutoff=args.before,
            output_dir=args.output_dir,
            limit=args.limit,
            after_finished_at=args.after_finished_at,
            after_job_id=args.after_job_id,
            job_type=args.job_type,
        )
    finally:
        await engine.dispose()


def main(argv: Sequence[str] | None = None) -> int:
    """Create a copy-only archive and print a metadata-only summary."""
    args = build_parser().parse_args(argv)
    summary = asyncio.run(_run_from_environment(args))
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


__all__ = [
    "archive_job_history",
    "build_parser",
    "main",
    "parse_cutoff",
    "verify_job_history_archive",
    "job_history_row_data",
]

if __name__ == "__main__":
    raise SystemExit(main())
