"""Offline contract tests for deterministic, bounded search planning."""

import pytest

from opportunity_agent.application.contracts.search_plan import SearchPlanRequest
from opportunity_agent.application.use_cases.discovery.plan_search import SearchPlanner


def test_planner_preserves_original_intent_and_generates_french_and_english_queries() -> None:
    request = SearchPlanRequest(
        intent="  Bourses   en intelligence artificielle au Bénin  ",
        categories=("scholarship",),
        topics=("intelligence artificielle",),
        topics_by_language={"fr": ("intelligence artificielle",), "en": ("AI",)},
        geographic_scope=("Benin", "Francophone Africa"),
        geographic_terms_by_language={
            "fr": ("Bénin", "Afrique francophone"),
            "en": ("Benin", "Francophone Africa"),
        },
        primary_language="fr",
        languages=("fr", "en"),
    )

    plan = SearchPlanner().plan(request)

    assert plan.original_intent == "Bourses en intelligence artificielle au Bénin"
    assert plan.queries[0].query == plan.original_intent
    assert plan.queries[0].family == "original"
    assert [query.language for query in plan.queries] == ["fr", "fr", "en"]
    assert "bourse" in plan.queries[1].query.casefold()
    assert "scholarship" in plan.queries[2].query.casefold()
    assert "AI" in plan.queries[2].query
    assert "intelligence artificielle" not in plan.queries[2].query
    assert "Benin" in plan.queries[2].query
    assert plan.geographic_scope == ("Benin", "Francophone Africa")


def test_hard_constraints_are_kept_in_each_expansion_and_soft_preferences_are_not_promoted() -> (
    None
):
    plan = SearchPlanner().plan(
        SearchPlanRequest(
            intent="Fully funded AI scholarships for African students",
            categories=("scholarship", "funding"),
            topics=("AI",),
            hard_constraints=("fully funded", "individual applicants only"),
            soft_preferences=("Europe preferred",),
            max_queries=5,
        )
    )

    expansions = plan.queries[1:]
    assert expansions
    for query in expansions:
        assert "fully funded" in query.query
        assert "individual applicants only" in query.query
        assert "Europe preferred" not in query.query
    assert plan.hard_constraints == ("fully funded", "individual applicants only")
    assert plan.soft_preferences == ("Europe preferred",)


def test_query_budget_is_strict_and_ids_are_stable() -> None:
    request = SearchPlanRequest(
        intent="Find opportunities",
        categories=("scholarship", "internship", "training"),
        max_queries=3,
    )

    planner = SearchPlanner()
    first = planner.plan(request)
    second = planner.plan(request)

    assert len(first.queries) == 3
    assert len(first.queries) <= first.max_provider_calls
    assert [query.query_id for query in first.queries] == ["q001", "q002", "q003"]
    assert first.queries == second.queries


def test_planner_deduplicates_equivalent_queries_and_normalizes_whitespace() -> None:
    plan = SearchPlanner().plan(
        SearchPlanRequest(
            intent="training AI",
            categories=("training",),
            topics=("AI", " ai "),
            languages=("fr",),
            primary_language="fr",
        )
    )

    assert len(plan.queries) == 2
    assert plan.queries[1].query == "formation bootcamp AI"


def test_geography_scope_is_not_confused_with_candidate_eligibility() -> None:
    plan = SearchPlanner().plan(
        SearchPlanRequest(
            intent="Opportunities open to African candidates worldwide",
            geographic_scope=("worldwide",),
            hard_constraints=("African nationality accepted",),
            languages=("en",),
            primary_language="en",
        )
    )

    assert plan.geographic_scope == ("worldwide",)
    assert plan.hard_constraints == ("African nationality accepted",)
    assert plan.queries[0].query == "Opportunities open to African candidates worldwide"


def test_request_rejects_unsupported_categories_languages_and_unselected_locales() -> None:
    with pytest.raises(ValueError, match="supported normalized"):
        SearchPlanRequest(intent="Search", categories=("unknown",))
    with pytest.raises(ValueError, match="languages"):
        SearchPlanRequest(intent="Search", languages=("fr", "fon"))
    with pytest.raises(ValueError, match="not selected"):
        SearchPlanRequest(
            intent="Search",
            languages=("fr",),
            primary_language="fr",
            geographic_terms_by_language={"en": ("Benin",)},
        )


def test_request_rejects_invalid_budgets_and_oversized_generated_queries() -> None:
    with pytest.raises(ValueError, match="query budget"):
        SearchPlanRequest(intent="Search", max_queries=13)
    with pytest.raises(ValueError, match="500-character"):
        SearchPlanner().plan(
            SearchPlanRequest(
                intent="Search",
                categories=("scholarship",),
                keywords=("x" * 160, "y" * 160, "z" * 160),
                hard_constraints=("fully funded",),
            )
        )


def test_planner_shares_query_budget_across_languages_and_reports_omissions() -> None:
    plan = SearchPlanner().plan(
        SearchPlanRequest(
            intent="Find opportunities in Benin",
            categories=("scholarship", "internship", "training"),
            max_queries=5,
        )
    )

    expansions = plan.queries[1:]
    assert [query.language for query in expansions] == ["fr", "en", "fr", "en"]
    assert [query.category for query in expansions] == [
        "scholarship",
        "scholarship",
        "internship",
        "internship",
    ]
    assert plan.unexpanded_categories == ("training",)
    assert plan.unexpanded_category_languages == ("training:fr", "training:en")
    assert plan.languages_without_expansion == ()


def test_planner_reports_a_language_that_could_not_receive_a_query() -> None:
    plan = SearchPlanner().plan(
        SearchPlanRequest(
            intent="Find opportunities",
            categories=("scholarship", "internship"),
            max_queries=2,
        )
    )

    assert plan.languages_without_expansion == ("en",)
    assert plan.unexpanded_categories == ("internship",)
    assert plan.unexpanded_category_languages == (
        "scholarship:en",
        "internship:fr",
        "internship:en",
    )
