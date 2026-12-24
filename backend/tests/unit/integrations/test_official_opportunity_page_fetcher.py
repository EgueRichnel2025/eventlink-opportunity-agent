"""Offline safety and extraction tests for official-provider page inspection."""

import httpx
import pytest

from opportunity_agent.integrations.official_opportunity_page_fetcher import (
    OfficialOpportunityPageFetcher,
)

HTML = b"""<!doctype html><html><head><title>Research Fellowship</title>
<meta name="description" content="Funding for graduate researchers"></head>
<body><h1>Research Fellowship 2027</h1><p>Application deadline: 15 March 2027.</p>
<a href="https://apply.provider.example/form">Apply now</a>
<a href="https://provider.example/about">Learn more</a><script>secret()</script></body></html>"""


def fetcher(handler, *, max_bytes: int = 128 * 1024):
    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=False, trust_env=False
    )
    return OfficialOpportunityPageFetcher(http_client=client, max_response_bytes=max_bytes), client


@pytest.mark.asyncio
async def test_fetches_bounded_page_and_extracts_visible_facts_and_links() -> None:
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200, headers={"content-type": "text/html; charset=utf-8"}, content=HTML
        )

    adapter, client = fetcher(handler)
    try:
        page = await adapter.fetch("https://provider.example/fellowship")
    finally:
        await client.aclose()

    assert seen[0].method == "GET"
    assert page.final_url == "https://provider.example/fellowship"
    assert page.title == "Research Fellowship"
    assert page.description == "Funding for graduate researchers"
    assert "Application deadline: 15 March 2027." in page.visible_text
    assert "secret()" not in page.visible_text
    assert page.links == (
        ("Apply now", "https://apply.provider.example/form"),
        ("Learn more", "https://provider.example/about"),
    )
    assert page.fetched_at.tzinfo is not None


@pytest.mark.asyncio
async def test_redirects_are_not_followed_or_trusted() -> None:
    requested = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(302, headers={"location": "https://untrusted.example/"})

    adapter, client = fetcher(handler)
    try:
        with pytest.raises(ValueError, match="redirect"):
            await adapter.fetch("https://provider.example/opportunity")
    finally:
        await client.aclose()
    assert requested == ["https://provider.example/opportunity"]


@pytest.mark.asyncio
async def test_rejects_non_html_response() -> None:
    adapter, client = fetcher(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/pdf"}, content=b"pdf"
        )
    )
    try:
        with pytest.raises(ValueError, match="content type"):
            await adapter.fetch("https://provider.example/opportunity")
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_rejects_oversized_response() -> None:
    adapter, client = fetcher(
        lambda request: httpx.Response(
            200, headers={"content-type": "text/html", "content-length": "2048"}, content=b"x"
        ),
        max_bytes=1024,
    )
    try:
        with pytest.raises(ValueError, match="size limit"):
            await adapter.fetch("https://provider.example/opportunity")
    finally:
        await client.aclose()


@pytest.mark.parametrize(
    "url",
    [
        "http://provider.example/opportunity",
        "https://127.0.0.1/admin",
        "https://localhost/opportunity",
        "https://user:pass@provider.example/opportunity",
        "file:///etc/passwd",
    ],
)
def test_rejects_unsafe_or_non_https_urls(url: str) -> None:
    with pytest.raises(ValueError):
        OfficialOpportunityPageFetcher.validate_url(url)


@pytest.mark.parametrize(
    "href",
    [
        "javascript:alert(1)",
        "data:text/html,unsafe",
        "https://127.0.0.1/admin",
        "https://[::1]/admin",
        "https://localhost./admin",
        "https://service.internal/apply",
        "https://user:pass@provider.example/apply",
        "https://provider.example:8443/apply",
    ],
)
@pytest.mark.asyncio
async def test_unsafe_link_destinations_are_not_exposed(href: str) -> None:
    html = f'<html><body><a href="{href}">Apply now</a></body></html>'.encode()
    adapter, client = fetcher(
        lambda request: httpx.Response(
            200, headers={"content-type": "text/html"}, content=html
        )
    )
    try:
        page = await adapter.fetch("https://provider.example/opportunity")
    finally:
        await client.aclose()

    assert page.links == ()


@pytest.mark.parametrize(
    ("destination_url", "expected"),
    [
        ("https://provider.example/application", True),
        ("https://PROVIDER.EXAMPLE./apply", True),
        ("https://apply.provider.example/form", False),
        ("https://forms.external.example/provider", False),
        ("https://provider.example.attacker.example/apply", False),
        ("javascript:alert(1)", False),
        ("https://user:pass@provider.example/apply", False),
    ],
)
@pytest.mark.asyncio
async def test_same_host_destination_requires_exact_safe_host(
    destination_url: str, expected: bool
) -> None:
    adapter, client = fetcher(
        lambda request: httpx.Response(
            200, headers={"content-type": "text/html"}, content=HTML
        )
    )
    try:
        page = await adapter.fetch("https://provider.example/fellowship")
    finally:
        await client.aclose()

    assert page.is_same_host_destination(destination_url) is expected
