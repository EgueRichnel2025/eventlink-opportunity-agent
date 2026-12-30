#!/usr/bin/env python3
"""Offline audit for the bilingual Search Planner contract corpus."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from opportunity_agent.application.contracts.search_plan import SearchPlanRequest
from opportunity_agent.application.use_cases.discovery.plan_search import SearchPlanner

DEFAULT_CORPUS = (
    Path(__file__).resolve().parents[2]
    / "tests/fixtures/search_benchmark/search_planner_cases.json"
)


def _build_request(payload: dict[str, Any]) -> SearchPlanRequest:
    for key in (
        "categories",
        "topics",
        "keywords",
        "geographic_scope",
        "hard_constraints",
        "soft_preferences",
        "languages",
    ):
        if key in payload:
            payload[key] = tuple(payload[key])
    for key in (
        "topics_by_language",
        "geographic_terms_by_language",
        "keywords_by_language",
    ):
        if key in payload:
            payload[key] = {language: tuple(terms) for language, terms in payload[key].items()}
    return SearchPlanRequest(**payload)


def audit_corpus(path: Path) -> dict[str, Any]:
    corpus = json.loads(path.read_text(encoding="utf-8"))
    if corpus.get("schema_version") != "search-planner-corpus-v1":
        raise ValueError("Unsupported Search Planner corpus schema version.")
    if corpus.get("provider_calls_performed") is not False:
        raise ValueError("The offline planner corpus must not claim provider calls.")
    if corpus.get("provider_quality_claims") is not False:
        raise ValueError("Planner-only corpus cannot claim provider quality.")

    cases = corpus.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("Search Planner corpus must contain at least one case.")

    identifiers: set[str] = set()
    categories: Counter[str] = Counter()
    languages: Counter[str] = Counter()
    regions: Counter[str] = Counter()
    query_count = 0
    checked_terms = 0
    unique_queries: set[str] = set()
    errors: list[str] = []
    planner = SearchPlanner()

    for case in cases:
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id or case_id in identifiers:
            errors.append(f"Invalid or duplicate case identifier: {case_id!r}")
            continue
        identifiers.add(case_id)
        try:
            request = _build_request(dict(case["request"]))
            plan = planner.plan(request)
        except (KeyError, TypeError, ValueError) as error:
            errors.append(f"{case_id}: invalid request: {error}")
            continue

        if not plan.queries or len(plan.queries) > request.max_queries:
            errors.append(f"{case_id}: query count violates its budget.")
        if plan.geographic_scope != request.geographic_scope:
            errors.append(f"{case_id}: geographic scope was changed.")
        expansion = [query for query in plan.queries if query.family == "category_expansion"]
        if request.categories and not expansion:
            errors.append(f"{case_id}: category expansion is missing.")
        if expansion and not any(query.language == request.primary_language for query in expansion):
            errors.append(f"{case_id}: primary-language expansion is missing.")

        for query in plan.queries:
            normalized = query.query.casefold()
            if normalized in unique_queries:
                # Cross-case repeats are useful evidence of query overlap, not a hard failure.
                pass
            unique_queries.add(normalized)
            query_count += 1
        all_queries = "\n".join(query.query for query in plan.queries).casefold()
        for term in case.get("expected_terms", []):
            checked_terms += 1
            if term.casefold() not in all_queries:
                errors.append(
                    f"{case_id}: expected term is absent from all planned queries: {term!r}"
                )

        for category in request.categories:
            categories[category] += 1
        for language in request.languages:
            languages[language] += 1
        for region in request.geographic_scope:
            regions[region] += 1

    passed = len(cases) - len(errors)
    return {
        "corpus_schema_version": corpus["schema_version"],
        "benchmark_type": corpus["benchmark_type"],
        "cases_total": len(cases),
        "cases_passed": passed,
        "cases_failed": len(errors),
        "queries_generated": query_count,
        "unique_queries_across_corpus": len(unique_queries),
        "required_terms_checked": checked_terms,
        "categories": dict(sorted(categories.items())),
        "languages": dict(sorted(languages.items())),
        "geographic_scopes": dict(sorted(regions.items())),
        "provider_calls_performed": 0,
        "provider_coverage_measured": False,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    args = parser.parse_args()
    try:
        result = audit_corpus(args.corpus)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Search Planner corpus audit failed: {error}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(
            "Search Planner corpus: "
            f"{result['cases_passed']}/{result['cases_total']} cases passed; "
            f"{result['queries_generated']} queries generated; "
            f"{result['required_terms_checked']} required terms checked."
        )
        print("This audit measures planner contracts only; provider coverage was not measured.")
        for error in result["errors"]:
            print(f"- {error}")
    return 0 if result["cases_failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
