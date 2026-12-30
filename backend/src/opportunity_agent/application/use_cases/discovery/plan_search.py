"""Deterministic query expansion without provider selection or network access."""

from opportunity_agent.application.contracts.search_plan import (
    PlannedSearchQuery,
    SearchPlan,
    SearchPlanRequest,
)

_CATEGORY_TERMS: dict[str, dict[str, tuple[str, ...]]] = {
    "scholarship": {"fr": ("bourse", "bourse d'études"), "en": ("scholarship", "study grant")},
    "internship": {"fr": ("stage", "stage professionnel"), "en": ("internship", "traineeship")},
    "training": {"fr": ("formation", "bootcamp"), "en": ("training", "bootcamp")},
    "hackathon": {
        "fr": ("hackathon", "concours d'innovation"),
        "en": ("hackathon", "innovation competition"),
    },
    "funding": {"fr": ("financement", "appel à projets"), "en": ("funding", "grant opportunity")},
    "event": {"fr": ("événement", "conférence"), "en": ("event", "conference")},
    "professional_opportunity": {
        "fr": ("opportunité professionnelle", "emploi"),
        "en": ("professional opportunity", "job opportunity"),
    },
    "learning_resource": {
        "fr": ("cours en ligne", "MOOC certification"),
        "en": ("online course", "MOOC certification"),
    },
}


class SearchPlanner:
    """Prepare a small, reproducible set of complementary FR/EN search queries.

    The planner never calls a provider, chooses a source, translates user constraints,
    changes eligibility, or persists results. Provider routing remains a Source Manager
    responsibility and is intentionally outside this first deterministic implementation.
    """

    def plan(self, request: SearchPlanRequest) -> SearchPlan:
        """Build an initial query set while preserving hard constraints and budgets."""
        planned: list[PlannedSearchQuery] = []
        seen_queries: set[str] = set()

        def add_query(
            *,
            query: str,
            language: str,
            family: str,
            category: str | None,
            rationale: str,
            criteria_refs: tuple[str, ...],
        ) -> None:
            normalized = " ".join(query.split())
            fingerprint = normalized.casefold()
            if fingerprint in seen_queries or len(planned) >= request.max_queries:
                return
            if len(normalized) > 500:
                raise ValueError(
                    "A generated search query exceeds the 500-character provider limit."
                )
            seen_queries.add(fingerprint)
            planned.append(
                PlannedSearchQuery(
                    query_id=f"q{len(planned) + 1:03d}",
                    query=normalized,
                    language=language,
                    family=family,
                    category=category,
                    rationale=rationale,
                    criteria_refs=criteria_refs,
                    max_results=request.max_results_per_query,
                )
            )

        add_query(
            query=request.intent,
            language=request.primary_language,
            family="original",
            category=None,
            rationale="Preserves the user's original search intent without reinterpretation.",
            criteria_refs=("intent",),
        )

        # Interleave languages category-by-category so the first locale cannot consume
        # the entire budget before another selected language receives a query.
        for category in request.categories:
            for language in request.languages:
                localized_topics = request.topics_by_language.get(language, request.topics)
                localized_keywords = request.keywords_by_language.get(language, ())
                geographic_terms = request.geographic_terms_by_language.get(language, ())
                category_terms = _CATEGORY_TERMS[category][language]
                parts = [*category_terms, *localized_topics, *request.keywords]
                parts.extend(localized_keywords)
                parts.extend(geographic_terms)
                # Hard constraints are deliberately retained in every generated variant.
                parts.extend(request.hard_constraints)
                criteria_refs = [f"categories.{category}"]
                if language in request.topics_by_language:
                    criteria_refs.extend(
                        f"topics_by_language.{language}.{index}"
                        for index, _ in enumerate(localized_topics)
                    )
                else:
                    criteria_refs.extend(
                        f"topics.{index}" for index, _ in enumerate(request.topics)
                    )
                criteria_refs.extend(
                    f"keywords.{index}" for index, _ in enumerate(request.keywords)
                )
                criteria_refs.extend(
                    f"keywords_by_language.{language}.{index}"
                    for index, _ in enumerate(localized_keywords)
                )
                criteria_refs.extend(
                    f"geographic_terms_by_language.{language}.{index}"
                    for index, _ in enumerate(geographic_terms)
                )
                criteria_refs.extend(
                    f"hard_constraints.{index}" for index, _ in enumerate(request.hard_constraints)
                )
                add_query(
                    query=" ".join(parts),
                    language=language,
                    family="category_expansion",
                    category=category,
                    rationale=(
                        "Combines the category's controlled bilingual vocabulary with "
                        "the supplied topics, keywords, geography terms and hard constraints."
                    ),
                    criteria_refs=tuple(criteria_refs),
                )

        expanded_categories = {query.category for query in planned if query.category is not None}
        expanded_category_languages = {
            (query.category, query.language)
            for query in planned
            if query.category is not None and query.family == "category_expansion"
        }
        expanded_languages = {
            query.language for query in planned if query.family == "category_expansion"
        }
        return SearchPlan(
            plan_version="search-plan-v1",
            original_intent=request.intent,
            primary_language=request.primary_language,
            languages=request.languages,
            categories=request.categories,
            geographic_scope=request.geographic_scope,
            hard_constraints=request.hard_constraints,
            soft_preferences=request.soft_preferences,
            unexpanded_categories=tuple(
                category for category in request.categories if category not in expanded_categories
            ),
            unexpanded_category_languages=tuple(
                f"{category}:{language}"
                for category in request.categories
                for language in request.languages
                if (category, language) not in expanded_category_languages
            ),
            languages_without_expansion=tuple(
                language for language in request.languages if language not in expanded_languages
            ),
            max_provider_calls=request.max_queries,
            max_results_per_query=request.max_results_per_query,
            queries=tuple(planned),
        )


__all__ = ["SearchPlanner"]
