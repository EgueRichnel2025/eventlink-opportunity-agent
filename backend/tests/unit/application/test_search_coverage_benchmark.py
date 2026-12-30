"""Tests for the offline, manually annotated search coverage evaluator."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from opportunity_agent.application.use_cases.discovery.evaluate_coverage import (
    canonicalize_publication_url,
    evaluate_search_coverage,
)


def reference_corpus() -> dict:
    return {
        "schema_version": "search-reference-corpus-v1",
        "corpus_id": "synthetic-test-corpus",
        "opportunities": [
            {
                "id": "benin-scholarship-001",
                "canonical_url": "https://www.example.org/bourse?utm_source=directory",
                "title": "Synthetic Benin scholarship",
                "categories": ["scholarship"],
                "geographic_scopes": ["benin", "international_open_to_africans"],
            },
            {
                "id": "francophone-internship-001",
                "canonical_url": "https://intern.example.net/training",
                "title": "Synthetic Francophone Africa internship",
                "categories": ["internship"],
                "geographic_scopes": ["francophone_africa"],
            },
            {
                "id": "international-funding-001",
                "canonical_url": "http://global.example.com/grants?ref=homepage",
                "title": "Synthetic international funding",
                "categories": ["funding"],
                "geographic_scopes": ["international_open_to_africans"],
            },
        ],
    }


def provider_run() -> dict:
    return {
        "schema_version": "search-provider-run-v1",
        "run_id": "synthetic-run-001",
        "provider_id": "synthetic-provider",
        "executed_at": "2026-12-30T12:00:00Z",
        "total_cost": 0.5,
        "currency": "USD",
        "queries": [
            {
                "query_id": "q001",
                "latency_ms": 100,
                "results": [
                    {
                        "url": "https://example.org/bourse?utm_medium=email",
                        "title": "Synthetic Benin scholarship",
                        "published_at": "2026-10-02",
                        "relevance_judgement": "relevant",
                    },
                    {
                        "url": "https://www.example.org/bourse?utm_source=duplicate",
                        "title": "Duplicate scholarship hit",
                        "relevance_judgement": "not_relevant",
                    },
                    {
                        "url": "https://news.example.edu/aid",
                        "title": "Unreviewed new result",
                        "published_at": "2025-01-01",
                    },
                ],
            },
            {
                "query_id": "q002",
                "latency_ms": 300,
                "results": [
                    {
                        "url": "https://www.intern.example.net/training/#overview",
                        "title": "Synthetic Francophone Africa internship",
                        "relevance_judgement": "not_relevant",
                    },
                    {
                        "url": "https://upcoming.example.info/opportunity",
                        "title": "Future publication date",
                        "published_at": "2027-01-05",
                    },
                    {
                        "url": "javascript:alert(1)",
                        "title": "Invalid URL must be ignored",
                    },
                ],
            },
        ],
    }


def test_canonicalize_publication_url_removes_tracking_and_fragments() -> None:
    assert (
        canonicalize_publication_url(
            "HTTPS://WWW.Example.org:443/opportunity/?utm_source=mail&id=12#details"
        )
        == "https://example.org/opportunity?id=12"
    )


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "https:///missing-host",
        "https://user:password@example.org/private",
        "",
        "x" * 4097,
    ],
)
def test_canonicalize_publication_url_rejects_non_public_or_malformed_urls(url: str) -> None:
    with pytest.raises(ValueError):
        canonicalize_publication_url(url)


def test_evaluator_computes_recall_precision_diversity_freshness_duplicates_latency_and_cost() -> (
    None
):
    report = evaluate_search_coverage(reference_corpus(), provider_run())

    assert report["reference_opportunities"] == 3
    assert report["known_opportunities_found"] == 2
    assert report["known_opportunity_recall"] == pytest.approx(2 / 3, abs=0.0001)
    assert [item["id"] for item in report["missed_reference_opportunities"]] == [
        "international-funding-001"
    ]
    assert report["category_coverage"]["scholarship"]["recall"] == 1.0
    assert report["category_coverage"]["funding"]["recall"] == 0.0
    assert report["geographic_coverage"]["benin"]["recall"] == 1.0
    assert report["geographic_coverage"]["international_open_to_africans"]["recall"] == 0.5

    assert report["raw_result_count"] == 6
    assert report["unique_result_count"] == 4
    assert report["invalid_result_url_count"] == 1
    assert report["duplicate_result_count"] == 1
    assert report["duplicate_rate"] == pytest.approx(1 / 5, abs=0.0001)
    assert report["manually_judged_results"] == 2
    assert report["relevant_results"] == 1
    assert report["not_relevant_results"] == 1
    assert report["unreviewed_results"] == 2
    assert report["annotated_precision"] == 0.5

    assert report["source_diversity"]["unique_domains"] == 4
    assert report["source_diversity"]["shannon_entropy"] == pytest.approx(1.3863, abs=0.0001)
    assert report["freshness"]["dated_unique_results"] == 3
    assert report["freshness"]["fresh_results"] == 1
    assert report["freshness"]["future_publication_dates"] == 1
    assert report["freshness"]["freshness_rate_among_dated"] == pytest.approx(1 / 3, abs=0.0001)

    assert report["provider_calls"] == 2
    assert report["latency_ms"]["p50"] == 200.0
    assert report["latency_ms"]["p95"] == 290.0
    assert report["cost"]["total_cost"] == 0.5
    assert report["cost"]["currency"] == "USD"
    assert report["cost"]["cost_per_manually_confirmed_usable_result"] == 0.5


def test_evaluator_does_not_invent_precision_when_results_are_unreviewed() -> None:
    run = provider_run()
    for query in run["queries"]:
        for result in query["results"]:
            result["relevance_judgement"] = "unreviewed"

    report = evaluate_search_coverage(reference_corpus(), run)

    assert report["annotated_precision"] is None
    assert report["relevant_results"] == 0
    assert report["cost"]["cost_per_manually_confirmed_usable_result"] is None


def test_evaluator_reports_cost_as_unavailable_when_no_cost_is_provided() -> None:
    run = provider_run()
    run.pop("total_cost")
    run.pop("currency")

    report = evaluate_search_coverage(reference_corpus(), run)

    assert report["cost"]["total_cost"] is None
    assert report["cost"]["currency"] is None
    assert report["cost"]["cost_per_manually_confirmed_usable_result"] is None


def test_evaluator_rejects_duplicate_reference_urls_and_unknown_judgements() -> None:
    corpus = reference_corpus()
    corpus["opportunities"].append(
        {
            "id": "duplicate-url",
            "canonical_url": "https://example.org/bourse?utm_source=another",
            "title": "Duplicate",
            "categories": ["scholarship"],
            "geographic_scopes": ["benin"],
        }
    )
    with pytest.raises(ValueError, match="duplicate canonical URLs"):
        evaluate_search_coverage(corpus, provider_run())

    run = provider_run()
    run["queries"][0]["results"][0]["relevance_judgement"] = "probably_relevant"
    with pytest.raises(ValueError, match="relevance_judgement"):
        evaluate_search_coverage(reference_corpus(), run)


@pytest.mark.parametrize(
    ("corpus", "run", "message"),
    [
        ({}, provider_run(), "schema_version"),
        (reference_corpus(), {}, "schema_version"),
        (reference_corpus(), {**provider_run(), "total_cost": -0.1}, "total_cost"),
        (reference_corpus(), {**provider_run(), "total_cost": float("nan")}, "total_cost"),
        (reference_corpus(), {**provider_run(), "total_cost": 1.0, "currency": None}, "currency"),
        (reference_corpus(), {**provider_run(), "executed_at": "not-a-date"}, "executed_at"),
    ],
)
def test_evaluator_rejects_invalid_run_or_corpus_metadata(
    corpus: dict,
    run: dict,
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        evaluate_search_coverage(corpus, run)


def test_evaluation_cli_reads_examples_and_emits_machine_readable_report() -> None:
    backend_root = Path(__file__).resolve().parents[3]
    corpus = backend_root / "tests/fixtures/search_benchmark/reference_corpus.example.json"
    run = backend_root / "tests/fixtures/search_benchmark/provider_run.example.json"
    script = backend_root / "scripts/validation/evaluate_search_coverage.py"

    completed = subprocess.run(
        [
            sys.executable,
            str(script),
            "--corpus",
            str(corpus),
            "--run",
            str(run),
            "--json",
        ],
        cwd=backend_root,
        check=False,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr + completed.stdout
    report = json.loads(completed.stdout)
    assert report["corpus_id"] == "synthetic-search-benchmark-example"
    assert report["provider_calls"] == 2
    assert report["known_opportunity_recall"] == pytest.approx(2 / 3, abs=0.0001)
