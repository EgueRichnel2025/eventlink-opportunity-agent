#!/usr/bin/env python3
"""Evaluate a provider run against a manually curated opportunity reference corpus."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, cast

from opportunity_agent.application.use_cases.discovery.evaluate_coverage import (
    evaluate_search_coverage,
)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read valid JSON from {path}: {error}") from error
    if not isinstance(value, dict):
        raise ValueError(f"JSON document at {path} must contain an object.")
    return cast(dict[str, Any], value)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--freshness-window-days", type=int, default=90)
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    args = parser.parse_args()

    try:
        report = evaluate_search_coverage(
            _read_json(args.corpus),
            _read_json(args.run),
            freshness_window_days=args.freshness_window_days,
        )
    except (OSError, ValueError) as error:
        print(f"Search coverage evaluation failed: {error}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    print(
        f"Known opportunity recall: {report['known_opportunities_found']}/"
        f"{report['reference_opportunities']} "
        f"({report['known_opportunity_recall']:.1%})"
    )
    print(
        f"Results: {report['unique_result_count']} unique / "
        f"{report['raw_result_count']} raw; "
        f"{report['duplicate_result_count']} duplicates "
        f"({report['duplicate_rate']:.1%})"
    )
    precision = report["annotated_precision"]
    print(
        f"Manually annotated precision: {precision:.1%}"
        if precision is not None
        else "Manually annotated precision: not available"
    )
    print(
        f"Source diversity: {report['source_diversity']['unique_domains']} domains; "
        f"Shannon entropy {report['source_diversity']['shannon_entropy']:.3f}"
    )
    print(
        f"Latency p50/p95: {report['latency_ms']['p50']:.1f}/{report['latency_ms']['p95']:.1f} ms"
    )
    cost = report["cost"]["cost_per_manually_confirmed_usable_result"]
    if cost is None:
        print("Cost per usable result: not available (cost or manual labels missing)")
    else:
        print(f"Cost per usable result: {cost:.6f} {report['cost']['currency']}")
    if report["missed_reference_opportunities"]:
        print("Missed known opportunities:")
        for missed in report["missed_reference_opportunities"]:
            print(f"- {missed['id']}: {missed['title']}")
    print("This evaluation makes no provider calls.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
