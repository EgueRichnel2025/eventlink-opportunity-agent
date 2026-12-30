"""Offline evaluator for known-opportunity coverage and provider search runs."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any, cast
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_REFERENCE_SCHEMA = "search-reference-corpus-v1"
_PROVIDER_RUN_SCHEMA = "search-provider-run-v1"
_JUDGEMENTS = frozenset({"relevant", "not_relevant", "unreviewed"})
_TRACKING_QUERY_KEYS = frozenset(
    {
        "fbclid",
        "gclid",
        "mc_cid",
        "mc_eid",
        "msclkid",
        "ref_src",
        "utm_campaign",
        "utm_content",
        "utm_medium",
        "utm_source",
        "utm_term",
    }
)


def canonicalize_publication_url(value: object) -> str:
    """Normalize a public HTTP(S) publication URL for exact-match evaluation."""
    if not isinstance(value, str) or not value.strip() or len(value) > 4096:
        raise ValueError("Publication URL must be a non-empty string of at most 4096 characters.")
    try:
        parts = urlsplit(value.strip())
        host = (parts.hostname or "").lower().rstrip(".")
        scheme = parts.scheme.lower()
        port = parts.port
    except ValueError as error:
        raise ValueError("Publication URL is invalid.") from error
    if scheme not in {"http", "https"} or not host:
        raise ValueError("Publication URL must use HTTP or HTTPS and contain a host.")
    if parts.username is not None or parts.password is not None:
        raise ValueError("Publication URL must not contain embedded credentials.")
    if host.startswith("www."):
        host = host[4:]
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    if port is not None and not (
        (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    ):
        host = f"{host}:{port}"
    path = parts.path.rstrip("/") or "/"
    query_pairs = [
        (key, item)
        for key, item in parse_qsl(parts.query, keep_blank_values=True)
        if key.casefold() not in _TRACKING_QUERY_KEYS and not key.casefold().startswith("utm_")
    ]
    query_pairs.sort()
    query = urlencode(query_pairs, doseq=True)
    return urlunsplit((scheme, host, path, query, ""))


def _parse_datetime(value: Any, *, field_name: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be an ISO-8601 datetime or date string.")
    raw = value.strip()
    try:
        parsed_date = date.fromisoformat(raw)
        parsed = datetime.combine(parsed_date, datetime.min.time(), tzinfo=UTC)
    except ValueError:
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError(f"{field_name} is not a valid ISO-8601 date.") from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _require_string(value: object, *, field_name: str, max_length: int = 160) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > max_length:
        raise ValueError(
            f"{field_name} must be a non-empty string of at most {max_length} characters."
        )
    return value.strip()


def _string_list(value: object, *, field_name: str, max_items: int = 20) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ValueError(f"{field_name} must be a list with at most {max_items} entries.")
    entries = cast(list[Any], value)
    if len(entries) > max_items:
        raise ValueError(f"{field_name} must be a list with at most {max_items} entries.")
    values: list[str] = []
    for entry in entries:
        values.append(_require_string(entry, field_name=field_name))
    return tuple(dict.fromkeys(values))


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return round(ordered[lower], 2)
    weight = position - lower
    return round(ordered[lower] * (1 - weight) + ordered[upper] * weight, 2)


def evaluate_search_coverage(
    reference_corpus: Mapping[str, Any],
    provider_run: Mapping[str, Any],
    *,
    freshness_window_days: int = 90,
) -> dict[str, Any]:
    """Compare one provider run with a manually curated known-opportunity corpus.

    This evaluator performs no network requests and makes no inference about
    opportunities that have not been manually annotated.
    """
    if reference_corpus.get("schema_version") != _REFERENCE_SCHEMA:
        raise ValueError(f"Reference corpus schema_version must be {_REFERENCE_SCHEMA!r}.")
    if provider_run.get("schema_version") != _PROVIDER_RUN_SCHEMA:
        raise ValueError(f"Provider run schema_version must be {_PROVIDER_RUN_SCHEMA!r}.")
    if type(freshness_window_days) is not int or not 1 <= freshness_window_days <= 3650:
        raise ValueError("Freshness window must be an integer between 1 and 3650 days.")

    corpus_id = _require_string(reference_corpus.get("corpus_id"), field_name="corpus_id")
    references_raw = reference_corpus.get("opportunities")
    if not isinstance(references_raw, list) or not references_raw:
        raise ValueError("Reference corpus must contain at least one opportunity.")
    references: dict[str, dict[str, Any]] = {}
    reference_urls: dict[str, str] = {}
    reference_entries = cast(list[Any], references_raw)
    for entry in reference_entries:
        if not isinstance(entry, Mapping):
            raise ValueError("Each reference opportunity must be an object.")
        reference_entry = cast(Mapping[str, Any], entry)
        reference_id = _require_string(reference_entry.get("id"), field_name="reference.id")
        if reference_id in references:
            raise ValueError(f"Duplicate reference opportunity id: {reference_id}.")
        canonical_url = canonicalize_publication_url(
            _require_string(
                reference_entry.get("canonical_url"),
                field_name=f"{reference_id}.canonical_url",
                max_length=4096,
            )
        )
        if canonical_url in reference_urls:
            raise ValueError(
                "Reference corpus contains duplicate canonical URLs for "
                f"{reference_urls[canonical_url]!r} and {reference_id!r}."
            )
        references[reference_id] = {
            "id": reference_id,
            "canonical_url": canonical_url,
            "title": _require_string(
                reference_entry.get("title"), field_name=f"{reference_id}.title", max_length=500
            ),
            "categories": _string_list(
                reference_entry.get("categories"), field_name=f"{reference_id}.categories"
            ),
            "geographic_scopes": _string_list(
                reference_entry.get("geographic_scopes"),
                field_name=f"{reference_id}.geographic_scopes",
            ),
        }
        reference_urls[canonical_url] = reference_id

    run_id = _require_string(provider_run.get("run_id"), field_name="run_id")
    provider_id = _require_string(provider_run.get("provider_id"), field_name="provider_id")
    executed_at = _parse_datetime(provider_run.get("executed_at"), field_name="executed_at")
    queries = provider_run.get("queries")
    if not isinstance(queries, list) or not queries:
        raise ValueError("Provider run must contain at least one query.")
    query_entries = cast(list[Any], queries)
    if len(query_entries) > 1000:
        raise ValueError("Provider run cannot contain more than 1000 queries.")

    total_cost = provider_run.get("total_cost")
    currency = provider_run.get("currency")
    if total_cost is not None:
        if (
            isinstance(total_cost, bool)
            or not isinstance(total_cost, (int, float))
            or not math.isfinite(total_cost)
            or total_cost < 0
        ):
            raise ValueError("total_cost must be a non-negative number.")
        if currency is None:
            raise ValueError("currency is required when total_cost is supplied.")
        currency = _require_string(currency, field_name="currency", max_length=8).upper()

    raw_result_count = 0
    invalid_url_count = 0
    query_latencies: list[float] = []
    unique_results: dict[str, dict[str, Any]] = {}

    for query_index, query in enumerate(query_entries):
        if not isinstance(query, Mapping):
            raise ValueError("Each provider query must be an object.")
        query_entry = cast(Mapping[str, Any], query)
        _require_string(query_entry.get("query_id"), field_name=f"queries[{query_index}].query_id")
        latency = query_entry.get("latency_ms")
        if (
            isinstance(latency, bool)
            or not isinstance(latency, (int, float))
            or not math.isfinite(latency)
            or latency < 0
        ):
            raise ValueError(f"queries[{query_index}].latency_ms must be non-negative.")
        query_latencies.append(float(latency))
        results = query_entry.get("results", [])
        if not isinstance(results, list):
            raise ValueError(f"queries[{query_index}].results must be a list.")
        result_entries = cast(list[Any], results)
        raw_result_count += len(result_entries)
        for result_index, result in enumerate(result_entries):
            if not isinstance(result, Mapping):
                raise ValueError("Each provider result must be an object.")
            result_entry = cast(Mapping[str, Any], result)
            raw_url = result_entry.get("url")
            try:
                canonical_url = canonicalize_publication_url(raw_url)
            except ValueError:
                invalid_url_count += 1
                continue
            parsed_host = urlsplit(canonical_url).hostname
            if parsed_host is None:
                invalid_url_count += 1
                continue
            judgement = result_entry.get("relevance_judgement", "unreviewed")
            if not isinstance(judgement, str) or judgement not in _JUDGEMENTS:
                raise ValueError(
                    f"queries[{query_index}].results[{result_index}].relevance_judgement "
                    "must be relevant, not_relevant or unreviewed."
                )
            publication_date = result_entry.get("published_at")
            parsed_publication_date = (
                _parse_datetime(
                    publication_date,
                    field_name=f"queries[{query_index}].results[{result_index}].published_at",
                )
                if publication_date is not None
                else None
            )
            if canonical_url not in unique_results:
                unique_results[canonical_url] = {
                    "url": canonical_url,
                    "host": parsed_host,
                    "title": result_entry.get("title")
                    if isinstance(result_entry.get("title"), str)
                    else "",
                    "relevance_judgement": judgement,
                    "published_at": parsed_publication_date,
                }
            else:
                existing = unique_results[canonical_url]
                if existing["relevance_judgement"] == "unreviewed" and judgement != "unreviewed":
                    existing["relevance_judgement"] = judgement
                if existing["published_at"] is None and parsed_publication_date is not None:
                    existing["published_at"] = parsed_publication_date
                if not existing["title"] and isinstance(result_entry.get("title"), str):
                    existing["title"] = result["title"]

    unique_result_count = len(unique_results)
    duplicate_count = raw_result_count - invalid_url_count - unique_result_count
    found_reference_urls = set(unique_results).intersection(reference_urls)
    found_reference_ids = {reference_urls[url] for url in found_reference_urls}
    missed = [
        {
            "id": reference["id"],
            "title": reference["title"],
            "url": reference["canonical_url"],
            "categories": list(reference["categories"]),
            "geographic_scopes": list(reference["geographic_scopes"]),
        }
        for reference in references.values()
        if reference["id"] not in found_reference_ids
    ]

    judged = [
        result
        for result in unique_results.values()
        if result["relevance_judgement"] in {"relevant", "not_relevant"}
    ]
    relevant_count = sum(result["relevance_judgement"] == "relevant" for result in judged)
    not_relevant_count = len(judged) - relevant_count
    unreviewed_count = sum(
        result["relevance_judgement"] == "unreviewed" for result in unique_results.values()
    )

    category_totals: Counter[str] = Counter()
    category_found: Counter[str] = Counter()
    geographic_totals: Counter[str] = Counter()
    geographic_found: Counter[str] = Counter()
    for reference in references.values():
        is_found = reference["id"] in found_reference_ids
        for category in reference["categories"]:
            category_totals[category] += 1
            if is_found:
                category_found[category] += 1
        for scope in reference["geographic_scopes"]:
            geographic_totals[scope] += 1
            if is_found:
                geographic_found[scope] += 1

    dated_results = [
        result for result in unique_results.values() if result["published_at"] is not None
    ]
    freshness_ages = [
        (executed_at - result["published_at"]).total_seconds() / 86400 for result in dated_results
    ]
    fresh_count = sum(0 <= age <= freshness_window_days for age in freshness_ages)
    future_count = sum(age < 0 for age in freshness_ages)
    freshness_rate = round(fresh_count / len(dated_results), 4) if dated_results else None

    host_counts = Counter(result["host"] for result in unique_results.values())
    host_total = sum(host_counts.values())
    host_probabilities = (
        [count / host_total for count in host_counts.values()] if host_total else []
    )
    shannon_entropy = (
        round(-sum(probability * math.log(probability) for probability in host_probabilities), 4)
        if host_probabilities
        else 0.0
    )

    return {
        "benchmark_schema_version": "search-coverage-report-v1",
        "corpus_id": corpus_id,
        "run_id": run_id,
        "provider_id": provider_id,
        "executed_at": executed_at.isoformat(),
        "reference_opportunities": len(references),
        "known_opportunities_found": len(found_reference_ids),
        "known_opportunity_recall": round(len(found_reference_ids) / len(references), 4),
        "missed_reference_opportunities": missed,
        "category_coverage": {
            category: {
                "found": category_found[category],
                "total": total,
                "recall": round(category_found[category] / total, 4),
            }
            for category, total in sorted(category_totals.items())
        },
        "geographic_coverage": {
            scope: {
                "found": geographic_found[scope],
                "total": total,
                "recall": round(geographic_found[scope] / total, 4),
            }
            for scope, total in sorted(geographic_totals.items())
        },
        "provider_calls": len(query_entries),
        "raw_result_count": raw_result_count,
        "unique_result_count": unique_result_count,
        "invalid_result_url_count": invalid_url_count,
        "duplicate_result_count": duplicate_count,
        "duplicate_rate": (
            round(duplicate_count / (raw_result_count - invalid_url_count), 4)
            if raw_result_count > invalid_url_count
            else 0.0
        ),
        "manually_judged_results": len(judged),
        "relevant_results": relevant_count,
        "not_relevant_results": not_relevant_count,
        "unreviewed_results": unreviewed_count,
        "annotated_precision": round(relevant_count / len(judged), 4) if judged else None,
        "source_diversity": {
            "unique_domains": len(host_counts),
            "domain_counts": dict(sorted(host_counts.items())),
            "shannon_entropy": shannon_entropy,
        },
        "freshness": {
            "window_days": freshness_window_days,
            "dated_unique_results": len(dated_results),
            "missing_publication_date_results": unique_result_count - len(dated_results),
            "fresh_results": fresh_count,
            "future_publication_dates": future_count,
            "freshness_rate_among_dated": freshness_rate,
        },
        "latency_ms": {
            "p50": _percentile(query_latencies, 0.50),
            "p95": _percentile(query_latencies, 0.95),
            "minimum": round(min(query_latencies), 2),
            "maximum": round(max(query_latencies), 2),
        },
        "cost": {
            "total_cost": float(total_cost) if total_cost is not None else None,
            "currency": currency,
            "cost_per_manually_confirmed_usable_result": (
                round(float(total_cost) / relevant_count, 6)
                if total_cost is not None and relevant_count > 0
                else None
            ),
        },
        "evaluation_limits": [
            (
                "Known-opportunity recall is exact canonical-URL matching; "
                "redirects and mirrors are not followed."
            ),
            (
                "Precision uses only manually annotated relevant/not_relevant results; "
                "unreviewed results are excluded."
            ),
            (
                "Source diversity counts unique hostnames and reports Shannon entropy; "
                "it does not establish source authority."
            ),
            (
                "Freshness is computed from publication dates supplied in the provider run, "
                "not from application deadlines."
            ),
            (
                "Cost per usable result is reported only when total_cost and manual "
                "relevance annotations are supplied."
            ),
            (
                "This evaluator performs no provider calls and does not establish "
                "eligibility or truthfulness."
            ),
        ],
    }


__all__ = ["canonicalize_publication_url", "evaluate_search_coverage"]
