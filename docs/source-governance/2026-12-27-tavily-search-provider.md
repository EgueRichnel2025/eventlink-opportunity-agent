# Tavily Web Search provider — 27 December 2026

## Decision and implementation state

Tavily is the first provider behind the provider-neutral Web search port. The implementation deliberately separates discovery leads from durable opportunity ingestion:

- `TavilySearchProvider` calls the documented Search endpoint with `basic` depth, bounded result count and response size.
- Search answers, raw page contents, images, crawl and extract payloads are not requested.
- Results are normalized in memory, URL-validated and deduplicated. The adapter and `SearchWeb` use case do not write `SourceItem`, canonical opportunity or search-response rows.
- `POST /api/v1/search/web` is protected by the same private service Bearer dependency as the curated catalogue. It remains in local compatibility mode while `OPPORTUNITY_CATALOG_SERVICE_TOKEN` is empty; when configured, the shared EventLink service token is required.
- `SearchWeb` checks the current source authorization for the exact tuple `SEARCH_PROVIDER / DISCOVER / application/json / opportunity_discovery` before external I/O and updates the separate operational-health observation after the attempt.
- The response explicitly says `persisted: false` and `results_are_verified_opportunities: false`. Search results are leads only; the official provider page must be inspected and its evidence evaluated before an item can be presented as verified.
- The source is registered in PostgreSQL as `01a2b7c3-bed6-735e-94e9-eb0e9b91e40f`, current governance revision 2, `APPROVED`. The approved scope is exactly `SEARCH_PROVIDER / DISCOVER / application/json / opportunity_discovery`.
- The active API container loads `SOURCE_SEARCH_TAVILY` with this source ID, `allow_keyless=true`, and no API key. This uses the documented keyless, rate-limited access mode; no paid key or payment card is configured.
- A successful request first recorded `ENABLED` (version 4). A later immediate request reached the keyless rate limit; the current operational state is `RATE_LIMITED` (version 7), observed by `tavily-search-v1`. Governance remains `APPROVED`; the operational state is a separate temporary availability signal.
- A fresh bounded live smoke test was run inside the API container on 27 December 2026. `POST /api/v1/search/web` returned HTTP 200 and five results for a French query about AI scholarships, internships and hackathons for African students in 2027. The response explicitly returned `persisted=false` and `results_are_verified_opportunities=false`. No SourceItem, canonical opportunity, or search-response row was created by this route.

## Free access and retention

Tavily documents a keyless mode using `X-Tavily-Access-Mode: keyless`. It requires no API key or payment card but is rate-limited and should be treated as a development/low-volume fallback. Its API-key free tier advertises 1,000 monthly credits without a payment card. Basic Search consumes one credit per request; advanced Search consumes two, so this adapter always requests basic Search.

Tavily's current platform terms and help-center guidance permit customers to store and display output within customer applications, subject to the terms and the rights of the underlying publishers. This is materially different from the standard Brave Search API plan, whose response-retention restrictions do not permit durable storage without a separate grant. Permission from Tavily does not grant copyright or reuse rights over third-party publisher content. For this first adapter, Akin does not persist the provider response at all; it uses live results as discovery leads and resolves the original publisher page through separately governed workflows.

References checked 27 December 2026:

- Tavily keyless mode: https://docs.tavily.com/documentation/keyless
- Tavily API credits: https://docs.tavily.com/documentation/api-credits
- Tavily Platform Terms: https://www.tavily.com/terms
- Tavily retention and output guidance: https://help.tavily.com/articles/1612400809-storing-caching-retaining-output
- Tavily governing terms: https://help.tavily.com/articles/3473422950-governing-terms-contracting-permissions
- Brave Search API Terms: https://api-dashboard.search.brave.com/terms-of-service

## Registering and approving Tavily

Use the project-owner OIDC account in `/docs` after clicking **Authorize**.

1. Call `POST /api/v1/admin/sources` with:

```json
{
  "source_name": "Tavily Search API",
  "change_reason": "Register Tavily as a governed Web search provider for bounded opportunity discovery."
}
```

2. Use the returned `source_id` in `POST /api/v1/admin/sources/{source_id}/approve` and approve only this initial operation:

```json
{
  "approved_uses": [
    {
      "access_method": "SEARCH_PROVIDER",
      "operation": "DISCOVER",
      "content_type": "application/json",
      "purpose": "opportunity_discovery"
    }
  ],
  "approved_hosts": [],
  "policy_reference": "https://www.tavily.com/terms",
  "policy_version": "Tavily Platform Terms of Service — updated 2026-05-04",
  "change_reason": "Owner approval for bounded live Web discovery. Search responses are transient and are not persisted by this adapter."
}
```

3. Add the returned UUID to the API environment. Keyless mode is the default and needs no API key:

```dotenv
SOURCE_SEARCH_TAVILY='{"source_id":"<TAVILY_SOURCE_UUID>","allow_keyless":true,"max_results":10}'
```

For the 1,000-credit free API-key tier, store the key only as a protected deployment secret and add it as `api_key` in this JSON setting; never commit it or paste it into chat. In either mode, review the current provider quotas before running recurring searches.

4. Recreate only the API service after updating the secret/environment:

```bash
docker compose up -d --no-deps --force-recreate api
```

5. Test `POST /api/v1/search/web` through the authenticated EventLink service proxy, which sends the shared service Bearer when configured:

```json
{
  "source_id": "<TAVILY_SOURCE_UUID>",
  "query": "bourses intelligence artificielle étudiants africains 2027",
  "max_results": 10,
  "topic": "general"
}
```

The route exposes live, unverified search leads. Akin backend already calls this endpoint during its existing search orchestration and converts hits into non-canonical, transient potential results. No search-response row or `SourceItem` is written by this Web search path. A future ingestion flow that stores results or page-derived content must have its own explicit `STORE_CONTENT` and `ANALYZE_CONTENT` approvals, along with publisher-specific rights assessment.

## Next work

- Complete the local EventLink `.env` binding using the already approved source ID and the shared Agent service Bearer; set the file mode to `0600`. The Akin client, result normalization, orchestration step and tests already exist, but the inspected local EventLink `.env` did not yet contain the three `OPPORTUNITY_AGENT_*` settings.
- Run an authenticated Akin → Agent HTTP test after the EventLink `.env` is configured and the EventLink backend is running. Keep raw search results transient and labelled as unverified leads.
- Integrate official opportunity sources (EU Funding & Tenders, DBAU and EURAXESS) through their own governed adapters rather than scraping provider results into a single unqualified feed.
- Benchmark coverage on a reproducible French/English corpus covering Benin, Francophone Africa and international opportunities.
- Add Brave Search as a separate adapter only if its transient-only response policy is enforced end-to-end.


## Activation smoke test — 27 December 2026

The live API test executed inside the existing `api` container, using its already-configured service Bearer and Tavily source binding without printing either secret. It returned five results over HTTP 200. The route response explicitly marked results as non-persistent and unverified. The only durable effect is the source operational health observation written by `SearchWeb`; no search result content was persisted.

EventLink/Akin's existing integration tests were also run in the established `/home/richnel/.venvs/eventlink-backend` environment with pytest plugin autoload disabled and `pytest_asyncio.plugin` enabled: **30 tests passed** across `test_agent_service.py` and `test_opportunity_agent_client.py`. This is unit-level evidence, not yet a complete Akin-to-live-Agent conversation test.


### Akin local connection and rate-limit verification — 27 December 2026

- EventLink's local `.env` now resolves through a symlink to `/home/richnel/.config/eventlink/eventlink-backend.env`. The containing directory is mode `0700` and the file is mode `0600`; this avoids relying on permission bits from the external `fuseblk` project drive. The file contains the approved Tavily source ID, the existing shared Agent service Bearer, the local Agent base URL and a 20-second request timeout. Secret values were not printed or committed.
- EventLink's existing `_fetch_web_search_leads()` was invoked using the EventLink backend virtual environment against the live Agent API. The request reached the governed Tavily route but returned HTTP 429 from keyless rate limiting. Akin mapped this to its explicit quota warning and returned no fabricated Web results. The source's current operational observation is therefore `RATE_LIMITED` version 7, while governance remains `APPROVED`.
- A local Akin orchestration check then loaded **803** live Grants.gov catalog records and ranked **7** results while preserving the simulated Tavily rate-limit warning. This confirms that Web search failure does not block the official catalog. It is not represented as a second live Tavily success.
- EventLink backend tests: **55 passed** across the full `backend/tests` suite, including the new regression that ensures a rate-limited Web search is not falsely named as a result source. Pytest reported 40 existing deprecation warnings from Starlette/AnyIO and python-jose.
- A Tavily free API key is the supported next step for steady use: current Tavily documentation states 1,000 monthly credits without a payment card. Keyless access remains a no-setup exploration mode and is explicitly rate-limited.


## Local runtime recheck — 28 December 2026

The observations below supersede the earlier `RATE_LIMITED` version 7 snapshot for the current local development runtime; the earlier 429 remains part of the historical incident record.

- PostgreSQL currently reports Tavily governance `APPROVED` at revision 2 and operational state `ENABLED` at version 8.
- The private Opportunity Agent environment has the Tavily source ID and API-key binding configured. The running API container confirms the provider setting is loaded.
- EventLink's private configuration uses the same Tavily source ID. Its service Bearer token matches the Opportunity Agent catalog service token; the running API container confirms that the catalog token is configured.
- The authenticated local catalog request returned HTTP 200. The first 10 records in the queried page were Grants.gov records. EU Funding & Tenders remains excluded from public catalog results because its current approved scope does not contain `REDISTRIBUTE_CONTENT`.
- The Akin → Tavily path had already been exercised successfully according to the 27 December addendum. This audit did not make a new Tavily search request.
- Local configuration proves that an API key is loaded; it does not prove the remaining credit balance or the account's current billing plan. Keep calls bounded and verify the provider's free allowance before increasing usage.
