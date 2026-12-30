"""CLI safety tests for historical match-evaluation backfill."""

import pytest

from opportunity_agent.maintenance.backfill_match_evaluations import build_parser


def test_backfill_defaults_to_bounded_dry_run() -> None:
    args = build_parser().parse_args([])

    assert args.apply is False
    assert args.limit == 100
    assert args.batch_size == 25
    assert args.after_candidate_id is None
    assert args.oldest_first is False


def test_backfill_requires_explicit_apply_and_accepts_resume_cursor() -> None:
    from uuid import UUID

    cursor = UUID("00000000-0000-0000-0000-000000000123")
    args = build_parser().parse_args(
        ["--apply", "--limit", "250", "--batch-size", "50", "--after-candidate-id", str(cursor)]
    )

    assert args.apply is True
    assert args.limit == 250
    assert args.batch_size == 50
    assert args.after_candidate_id == cursor
    assert args.oldest_first is False


def test_backfill_can_explicitly_scan_oldest_candidates_first() -> None:
    args = build_parser().parse_args(["--oldest-first"])

    assert args.oldest_first is True


@pytest.mark.parametrize(
    "arguments", [["--limit", "0"], ["--limit", "5001"], ["--batch-size", "101"]]
)
def test_backfill_rejects_unbounded_arguments(arguments: list[str]) -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(arguments)
