# X API v2 — Recent Search provider

**Date:** 28 December 2026
**Project:** EventLink / Akin
**Implementation status:** local adapter and offline tests added; source registered and runtime binding verified on 28 December 2026; governance is `APPROVED` at revision 2 for `DISCOVER` only. Operational state remains `UNSET`; no live X request has been sent.

## Scope

The adapter uses the official X API v2 Recent Search endpoint (GET /2/tweets/search/recent) with an app-only Bearer Token. It searches public posts from the last seven days. It does not use the full archive, user timelines, private content, browser sessions, scraping, or automated pagination.

The provider implements Opportunity Agent's existing WebSearchProvider port. It is a transient discovery provider, not a source-item ingestion connector. Results keep their X permalink and publication timestamp and remain unverified leads. The adapter does not persist returned post text.

## Request bounds and cost

X currently charges **US$0.005 per Post returned**. Recent Search requires max_results of at least 10. Accordingly:

- the default configured upstream cap is 10 posts per search (maximum configurable cap: 20);
- if Akin requests fewer than 10 visible leads, the adapter still requests 10 from X and then truncates the displayed leads; the upstream response can therefore cost up to US$0.05 at the default cap;
- a cap of 20 can cost up to US$0.10 per search;
- only one page is requested; next_token is deliberately not followed;
- X documents a 24-hour UTC deduplication window for previously read resources; the returned `credits_used` is an upper-bound post count, not a guarantee of the exact final charge;
- no live API call is part of implementation or unit testing.

Before activation, confirm the cap and available X credits in the Developer Console. Disable the provider by removing its SOURCE_SEARCH_X_RECENT binding; a missing binding cannot be queried through the provider registry.

## Governance required

Register an X API v2 Recent Search source and approve only:

- Access method: SEARCH_PROVIDER
- Operation: DISCOVER
- Purpose: opportunity_discovery
- MIME type: application/json

Do not approve STORE_CONTENT, ANALYZE_CONTENT, FETCH_DETAILS, or REDISTRIBUTE_CONTENT for this provider through this binding. The current adapter is deliberately limited to transient discovery, and opening/verification of the original X post must follow a separately authorized workflow.

The source must be APPROVED and operationally ENABLED before calls can succeed. A token by itself does not bypass the governance preflight.

## Configuration

The API container accepts the structured SOURCE_SEARCH_X_RECENT setting:

    SOURCE_SEARCH_X_RECENT='{"source_id":"<approved-x-source-uuid>","bearer_token":"<X_API_BEARER_TOKEN>","max_results":10}'

The Bearer Token is stored as a Pydantic SecretStr, passed only in the Authorization header, and must never be printed or committed. The source UUID must be the registered X source, not the Tavily or Brave UUID.

## Registration and local runtime state (28 December 2026)

The source was registered by the project owner in the Opportunity Agent governance API:

- Source ID: `01a2ba0e-3119-73ef-bd76-5b1994f5f0a3`
- Source name: `X API — Recent Search`
- Current governance state: `APPROVED`, version 2 (owner approval returned HTTP 200 on 28 December 2026).
- Current operational state: `UNSET`; no live request has been sent.

The app-only Bearer Token is stored outside the repository in `~/.config/eventlink-opportunity-agent/x_bearer_token` (mode `0600`). The private Opportunity Agent environment file binds that token to this source ID through `SOURCE_SEARCH_X_RECENT`, with `max_results=10` (mode `0600`). The API image was rebuilt from the current repository, the runtime settings loaded the X provider successfully, and `/health/ready` returned ready. No token value is printed or committed.

The API initially returned HTTP 500 on the approval attempt because PostgreSQL was at Alembic revision `0020_match_resolution_acquisition_rotation` while the application expected `0025_source_item_validation_assessments`; in particular, `source_authorization_versions.authoritative_fields` was missing. The standard Compose `migrate` service successfully applied revisions `0021`–`0025` on 28 December 2026. The database now reports revision `0025_source_item_validation_assessments`, the missing JSONB column exists, and API readiness is healthy. After the local database migration reached revision `0025_source_item_validation_assessments`, the owner retried approval through the authenticated API. The API returned HTTP 200 and the source became `APPROVED` at revision 2 with the exact `SEARCH_PROVIDER / DISCOVER / application/json / opportunity_discovery` scope. No storage, content-analysis, detail-fetching, or redistribution scope was granted.

The focused offline test suite passed: 24 tests across the X adapter, WebSearch settings, and web-search routes. No live X request was sent. Governance approval is now present, but the operational state is still `UNSET`. The policy may use a first discovery request as the initial operational probe; that request contacts X and incurs usage charges. Do not trigger it during setup, tests, or routine validation without a separate explicit budget authorization. EventLink currently has no X source ID configured and its X search toggle defaults to false, so Akin does not invoke this provider.

## X policy guardrails reviewed before activation

The registered use case is limited to read-only public Recent Search for opportunity discovery. The binding must not be expanded to storage, detail fetching, or redistribution without a separate policy review and approval. The service must not use X Content to train or fine-tune foundation/frontier models, infer sensitive personal attributes, or conduct surveillance. It must protect the credentials and data, preserve attribution and links to X, respect protected-account visibility, and remove/refresh content if it is deleted, modified, suspended, or made protected. X's policy requires removal or modification as soon as reasonably possible and, on a request, within 24 hours. Full hydrated content must not be bulk redistributed; the X policy restricts third-party redistribution and specifies limited conditions for sharing hydrated objects.

The current published pay-per-use rate lists Post reads at US$0.005 per returned Post. With the connector's required minimum of 10 results, a full response at the configured cap can cost up to US$0.05 per search. Prices can change; verify the Developer Console before authorizing a live request.

## References

- Recent Search quickstart: https://docs.x.com/x-api/posts/search/quickstart/recent-search
- Recent Search introduction: https://docs.x.com/x-api/posts/search/introduction
- Pricing: https://docs.x.com/x-api/getting-started/pricing
- Rate limits: https://docs.x.com/fundamentals/rate-limits


## Final local state — 28 December 2026

- PostgreSQL current governance row: `APPROVED`, revision 2; approved scope remains exactly `SEARCH_PROVIDER / DISCOVER / application/json / opportunity_discovery`.
- PostgreSQL operational row: absent (`UNSET`). No direct X request was made during the audit.
- The Opportunity Agent private environment and API container contain the X provider binding and Bearer credential; values are secret and are not recorded here.
- EventLink's private environment contains no `OPPORTUNITY_AGENT_X_SEARCH_SOURCE_ID` and no true `OPPORTUNITY_AGENT_X_SEARCH_ENABLED` setting. The application default is false.
- The 24 focused X provider/configuration/route tests are offline tests. They do not contact X and do not validate a paid live query.
- Keep the direct provider unused while the project prioritizes no-cost sources.
