"""Reproducible offline planner corpus validation."""

import json
import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[3]
CORPUS = BACKEND_ROOT / "tests/fixtures/search_benchmark/search_planner_cases.json"
AUDITOR = BACKEND_ROOT / "scripts/validation/audit_search_planner_corpus.py"


def test_search_planner_reference_corpus_is_valid_and_bilingual() -> None:
    result = subprocess.run(
        [sys.executable, str(AUDITOR), "--corpus", str(CORPUS), "--json"],
        cwd=BACKEND_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr + result.stdout
    report = json.loads(result.stdout)
    assert report["cases_total"] == 16
    assert report["cases_passed"] == 16
    assert report["cases_failed"] == 0
    assert set(report["languages"]) == {"en", "fr"}
    assert set(report["categories"]) == {
        "event",
        "funding",
        "hackathon",
        "internship",
        "learning_resource",
        "professional_opportunity",
        "scholarship",
        "training",
    }
    assert report["provider_calls_performed"] == 0
    assert report["provider_coverage_measured"] is False
