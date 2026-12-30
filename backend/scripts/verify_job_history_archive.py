"""Verify the integrity and complete timelines of an exported Job History archive."""

import argparse
import json
from pathlib import Path

from opportunity_agent.maintenance.job_history_archive import verify_job_history_archive


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "archive_dir", type=Path, help="Directory containing manifest and gzip payload."
    )
    args = parser.parse_args()
    summary = verify_job_history_archive(args.archive_dir)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
