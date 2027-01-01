# Free/open provider batch — intake and implementation gate

**Review date:** 1 January 2027
**Purpose:** identify providers whose public API/feed is free and whose published reuse terms support EventLink's intended public, potentially commercial catalogue.
**State:** verified intake; no new source has been registered, approved, bound to runtime, or ingested by this dossier alone.

## Admission rule

A provider is admitted to the implementation queue only where (1) the public access method is free, (2) the provider's own terms explicitly support the intended reuse or a clear open licence applies, and (3) EventLink can retain attribution and a canonical source link. A free endpoint is not, by itself, a reuse licence. Third-party documents, logos, images, personal data, and source links retain their own rights. Do not fetch or transfer media. Do not infer eligibility, funding, geography, or deadlines.

## Green cohort — eligible for technical integration subject to EventLink source-governance approval

### 1. Grants.watch

- Access: public read-only JSON API v2, no API key; RSS feed for all open calls.
- API: `https://grants.watch/api/v2/opportunities?limit=50`
- RSS: `https://grants.watch/feeds/open-calls.xml`
- Documentation/licence: `https://grants.watch/data`
- Licence: CC BY 4.0 applies to the registry data exposed by Grants.watch. Credit Grants.watch and link to it. The underlying source records/quoted text retain their own terms; the registry explicitly does not include original source text in public record exports.
- Technical probe: RSS returned HTTP 200 (`application/rss+xml`); JSON API returned HTTP 200 (`application/json`).
- Proposed scope: `OFFICIAL_API / CHECK_HEALTH / application/json / source_health_monitoring`; `OFFICIAL_API / DISCOVER / application/json / opportunity_discovery`; `OFFICIAL_API / STORE_CONTENT / application/json / opportunity_discovery`; `OFFICIAL_API / ANALYZE_CONTENT / application/json / opportunity_discovery`; `OFFICIAL_API / REDISTRIBUTE_CONTENT / application/json / opportunity_discovery`. For RSS alternative, use `PUBLIC_FEED` and `application/rss+xml` with the same operations. Keep source links, Grants.watch attribution, null/unknown semantics, and source evidence. Do not redistribute quoted original-source content.
- Priority: P1.

### 2. TED — Tenders Electronic Daily

- Access: anonymous public Search API; `POST https://api.ted.europa.eu/v3/notices/search`; no API key for searching/retrieving published notices.
- Documentation: `https://docs.ted.europa.eu/api/latest/search.html`
- Reuse: TED legal notice says notices published in the Supplement to the Official Journal of the EU can be reused commercially or non-commercially unless otherwise noted. Editorial content on TED/SIMAP is CC BY 4.0. Additional rights may apply to third-party works or identifiable people.
- Technical probe: API root without POST returned HTTP 405, consistent with a POST search endpoint; the documentation explicitly describes the anonymous endpoint.
- Proposed scope: `OFFICIAL_API / CHECK_HEALTH / application/json / source_health_monitoring`; `OFFICIAL_API / DISCOVER / application/json / opportunity_discovery`; `OFFICIAL_API / STORE_CONTENT / application/json / opportunity_discovery`; `OFFICIAL_API / ANALYZE_CONTENT / application/json / opportunity_discovery`; `OFFICIAL_API / REDISTRIBUTE_CONTENT / application/json / opportunity_discovery` for published notice fields only. Keep TED notice ID, direct notice URL, publisher, retrieval time and attribution. Exclude third-party attachments/media unless separately licensed.
- Priority: P1.

### 3. World Bank Group — Finances One Procurement Notice

- Access: public dataset API and bulk JSON/CSV downloads; daily-updated procurement notices.
- Dataset: `https://financesone.worldbank.org/d/DS00979`
- Terms: `https://financesone.worldbank.org/terms`
- Licence: dataset metadata states CC BY 4.0 International. Finances One terms warn that third-party-contributed data can have different terms; ingest only rows/fields whose dataset/source licence is confirmed as World Bank CC BY 4.0 and skip third-party restricted rows.
- Technical verification: official dataset page reports public classification, API and bulk download access, worldwide coverage and daily updates. Do not assume every linked procurement document is covered by the dataset licence.
- Proposed scope: `OFFICIAL_API / CHECK_HEALTH / application/json / source_health_monitoring`; `OFFICIAL_API / DISCOVER / application/json / opportunity_discovery`; `OFFICIAL_API / STORE_CONTENT / application/json / opportunity_discovery`; `OFFICIAL_API / ANALYZE_CONTENT / application/json / opportunity_discovery`; `OFFICIAL_API / REDISTRIBUTE_CONTENT / application/json / opportunity_discovery` for eligible licensed dataset fields only. Keep dataset attribution, project/notice identifiers and canonical procurement link. No attachment mirroring.
- Priority: P1.

### 4. South Africa National Treasury — eTender Transparency Portal

- Access: public OCDS REST API and downloadable OCDS CSV/JSON/XLSX.
- Portal: `https://data.etenders.gov.za/`
- API docs: `https://ocds-api.etenders.gov.za/index.html`
- Licence: portal states CC BY 4.0 for its published procurement dataset. The portal explicitly warns that the API/download covers only a subset of the eTender portal's full procurement data.
- Technical verification: portal returned HTTP 200; API docs expose OCDS Releases endpoints. No claim of full national coverage.
- Proposed scope: `OFFICIAL_API / CHECK_HEALTH / application/json / source_health_monitoring`; `OFFICIAL_API / DISCOVER / application/json / opportunity_discovery`; `OFFICIAL_API / STORE_CONTENT / application/json / opportunity_discovery`; `OFFICIAL_API / ANALYZE_CONTENT / application/json / opportunity_discovery`; `OFFICIAL_API / REDISTRIBUTE_CONTENT / application/json / opportunity_discovery`. Preserve OCID, release IDs, publisher attribution, links and licence; do not mirror tender documents.
- Priority: P1.

### 5. The Stack Jobs API

- Access: free read-only REST endpoint, no account; publishable API key required. Public endpoint: `https://cvybaiwpmbqykurtdned.supabase.co/rest/v1/jobs_public`.
- Documentation/terms: `https://jobs.trythestack.co/developers/docs/quickstart`
- Reuse: provider explicitly permits commercial use; requires a followed “Jobs from The Stack” link next to displayed jobs, a link to each job page on The Stack, and applications routed to the job's `job_url`. About one request/second; cache responses; jobs refresh daily.
- Coverage: visa-sponsored technology jobs in Europe and remote roles open to people in Europe; do not imply global or Benin eligibility.
- Proposed scope: `OFFICIAL_API / CHECK_HEALTH / application/json / source_health_monitoring`; `OFFICIAL_API / DISCOVER / application/json / opportunity_discovery`; `OFFICIAL_API / STORE_CONTENT / application/json / opportunity_discovery`; `OFFICIAL_API / ANALYZE_CONTENT / application/json / opportunity_discovery`; `OFFICIAL_API / REDISTRIBUTE_CONTENT / application/json / opportunity_discovery`. Keep both The Stack listing URL and employer `job_url`, attribution link, and country/visa restrictions as published.
- Priority: P2.

## Excluded or held — not admitted as “free and problem-free” yet

- USAJOBS: API requires registration/key. Although the published terms describe broad public-data reuse, there is conflicting/ambiguous 2026 material concerning redistribution as a standalone feed/product. Hold until the exact current API terms and intended EventLink display model are reconciled; do not request or use a key yet.
- Microsoft Learn: API is free but authenticated/onboarded; it provides metadata and links, not permission to reproduce course content. Treat as link-only metadata integration after confirming Microsoft API terms and onboarding requirements.
- Uganda PPDA, Tanzania NeST, Ghana CoST, Kenya PPRA, Nigeria NOCOPO: source-specific licence/coverage and live endpoint conditions need to be re-verified before admission. Do not infer rights from OCDS format or from a general Open Contracting licence.
- Nematek Avenir and Brabble: partner/API conditions or selective reuse rules require separate review; not “no-problem” sources.
- Any web-only scholarship/job board without an explicit data/API reuse permission remains excluded from automated ingestion.

## EventLink governance and activation checklist

For each admitted source, separately:

1. Implement a fixed-host, bounded connector (HTTPS only, public-network DNS validation, redirects disabled, response-size limits, rate limiting, pagination and stable cursors).
2. Add deterministic metadata extraction and tests for IDs, titles, dates, categories, canonical links, attribution, source evidence, and unknown values.
3. Register the source using the authenticated owner API; leave `REVIEW_REQUIRED` until the owner approves the exact proposed scopes and policy reference/version.
4. Configure the real approved UUID in the private `.env` only after approval; never use placeholder UUIDs or bypass governance through direct database writes.
5. Verify API, worker and scheduler configuration; run health and discovery; inspect persisted counts, assertions and canonical projections; verify Akin results and Flutter attribution/link rendering.
6. Keep this provider's licence/attribution and source-specific eligibility caveats in the public result. Remove expired/withdrawn listings on subsequent syncs.

No commits, pushes, merges, database writes, registrations, approvals, or runtime activations are performed by this intake document.

## Implementation progress — Grants.watch (1 January 2027)

**Code state:** connector and deterministic metadata extractor implemented locally and tested.
**Runtime state:** intentionally not configured or ingesting.
**Governance state:** no EventLink source record has yet been registered/approved for this connector.

Implemented files:

- `backend/src/opportunity_agent/integrations/grants_watch_api_connector.py`
- `backend/src/opportunity_agent/integrations/grants_watch_metadata_extractor.py`
- `backend/tests/unit/integrations/test_grants_watch_api_connector.py`

Wired into typed `SOURCE_CONNECTOR_GRANTS_WATCH` configuration, registry creation, catalog source allowlist, task-service assertion extraction and Compose API/worker/scheduler environment. The default is `null`; no UUID is configured.

The connector uses only `GET https://grants.watch/api/v2/opportunities`, validates JSON response size/content type, validates the provider snapshot and opaque cursor, preserves pagination tokens, pins access to the fixed official host through the shared public-network transport, disables redirects, and stores only normalized Grants.watch registry fields. It does not copy source-page descriptions, full text, attachments or media. Original-source and application URLs are retained as links only; no linked URL is fetched.

Live read-only probe on 1 January 2027:

- API health envelope: HTTP 200, `application/json` (1,835 bytes).
- Discovery: 10 valid normalized registry items.
- Opaque next cursor: present.
- Canonical listing links: `https://grants.watch/programs/...`.

Offline verification:

- Grants.watch connector and source-configuration tests: 26 passed.
- Ruff checks passed for all touched connector, extractor, configuration, task-service and test files.
- No source registration/approval, `.env` change, service restart, database write, commit, push or merge performed.

**Important quality note:** Grants.watch registry records can contain expired deadlines despite the open-calls label. EventLink must preserve the exact `closes` date and let the existing expiry/status logic suppress expired calls; never infer that a record is open solely because it appears in the API response.

### Implementation progress — The Stack (1 January 2027)

**Code state:** connector and deterministic metadata extractor implemented locally and tested.
**Runtime state:** intentionally not configured or ingesting.
**Governance state:** no EventLink source record has yet been registered/approved for this connector.

Implemented files:

- `backend/src/opportunity_agent/integrations/the_stack_jobs_api_connector.py`
- `backend/src/opportunity_agent/integrations/the_stack_metadata_extractor.py`
- `backend/tests/unit/integrations/test_the_stack_jobs_api_connector.py`

Wired into typed `SOURCE_CONNECTOR_THE_STACK_JOBS` configuration, registry creation, catalog source allowlist, task-service assertion extraction and Compose API/worker/scheduler environment. The default is `null`; no UUID is configured. The documented publishable read-only API key is used only for the public `jobs_public` view; no private account credentials are used.

The connector requests only structured fields, requires a valid PostgREST `Content-Range`, uses bounded offset pagination, validates the employer application URL as HTTPS, and constructs the canonical The Stack listing URL from its slug. It preserves both links and the exact required followed attribution (`Jobs from The Stack` linked to `https://jobs.trythestack.co`). No job descriptions, employer pages, images or attachments are fetched or stored.

Live read-only probe on 1 January 2027:

- Health: HTTP 200, `application/json` (402 bytes).
- Discovery: 10 structured jobs.
- Provider-reported total: 4,199 active jobs.
- Pagination: next offset 10.
- Sample listing URLs resolve to the official `jobs.trythestack.co/jobs/...` namespace; application URLs remain employer-owned links.

Offline verification:

- Grants.watch + The Stack connector and configuration tests: 30 passed.
- Ruff checks passed for all touched connector, extractor, configuration, task-service and test files.
- No source registration/approval, `.env` change, service restart, database write, commit, push or merge performed.

**Coverage caveat:** The Stack focuses on visa-sponsored technology jobs in Europe and remote roles open to people in Europe. Neither a remote label nor a country field is treated as proof that a Beninese applicant is eligible. The API view contains active jobs only; disappearance from the view is not yet a dedicated per-listing closure event in EventLink, so stale-item reconciliation needs a later provider-specific status pass.

### Implementation progress — World Bank Procurement Notice (1 January 2027)

**Code state:** connector and deterministic metadata extractor implemented locally and tested.
**Runtime state:** intentionally not configured or ingesting.
**Governance state:** no EventLink source record has yet been registered/approved for this connector.

Implemented files:

- `backend/src/opportunity_agent/integrations/world_bank_procurement_api_connector.py`
- `backend/src/opportunity_agent/integrations/world_bank_procurement_metadata_extractor.py`
- `backend/tests/unit/integrations/test_world_bank_procurement_api_connector.py`

Wired into typed `SOURCE_CONNECTOR_WORLD_BANK_PROCUREMENT` configuration, registry creation, catalog source allowlist, task-service assertion extraction and Compose API/worker/scheduler environment. The default is `null`; no UUID is configured.

The connector reads only dataset `DS00979`, resource `RS00909`, with bounded `top`/`skip` pagination and a 5 MiB response cap. It validates the response envelope and restricts canonical notice links to the World Bank procurement-detail host/path. It preserves notice/project identifiers, published country, procurement method, sectors, publication/deadline dates, attribution and the official notice URL. It does not fetch linked tender documents or other attachments. The country field is explicitly treated as procurement location, never bidder eligibility.

Live read-only probe on 1 January 2027:

- Health: HTTP 200, `application/json` (935 bytes).
- Discovery: 5 normalized records.
- Dataset count returned by API: 430,209 records.
- Pagination: next offset 5.
- Canonical notice links use `projects.worldbank.org/en/projects-operations/procurement-detail/...`.

Offline verification:

- Grants.watch + The Stack + World Bank connector and configuration tests: 34 passed.
- Ruff checks passed for all touched files.
- No source registration/approval, `.env` change, service restart, database write, commit, push or merge performed.

**Freshness/eligibility caveat:** the dataset contains historical notices, including deadlines in 2005. EventLink must rely on the explicit deadline and existing expiry handling; it must not surface old records as open merely because the dataset returns them. The dataset page warns that some Finances One platform content can be third-party data with separate terms; the connector does not fetch or reproduce linked documents and should be limited to the identified World Bank-produced dataset fields.

### Implementation progress — TED Search API v3 (1 January 2027)

**Code state:** connector and deterministic metadata extractor implemented locally and tested.
**Runtime state:** intentionally not configured or ingesting.
**Governance state:** no EventLink source record has yet been registered/approved for this connector.

Implemented files:

- `backend/src/opportunity_agent/integrations/ted_notices_api_connector.py`
- `backend/src/opportunity_agent/integrations/ted_notices_metadata_extractor.py`
- `backend/tests/unit/integrations/test_ted_notices_api_connector.py`

Wired into typed `SOURCE_CONNECTOR_TED_NOTICES` configuration, registry creation, catalog source allowlist, task-service assertion extraction and Compose API/worker/scheduler environment. The default is `null`; no UUID is configured.

The connector uses the anonymous TED Search API v3 with an expert query limited to the last 30 days and contract-notice / prior-information-notice types used for competition. It uses `ACTIVE`, latest-version and opaque iteration-token pagination, validates the response envelope and timeout state, and stores only a bounded set of notice metadata. Multilingual titles and buyer names prefer French, then English, then available language values. It preserves lot-specific deadlines; a single scalar deadline is asserted only when the lot deadlines agree. It constructs and validates the official TED notice URL. It does not download XML, PDF, attachments or media.

The deterministic extractor maps the filtered contract-notice family to EventLink `TENDER` as an **INFERRED** category with an explicit rule and the original `notice-type` as evidence. It does not treat the buyer's country as bidder eligibility.

Live read-only probe on 1 January 2027:

- Health: HTTP 200, `application/json` (6,800 bytes).
- Discovery: 5 normalized notices.
- Opaque iteration cursor: present.
- French titles were selected where available; canonical links resolve to `ted.europa.eu/en/notice/-/detail/...`.

Offline verification:

- Grants.watch + The Stack + World Bank + TED connector and configuration tests: 38 passed.
- Ruff checks passed for all touched files.
- No source registration/approval, `.env` change, service restart, database write, commit, push or merge performed.

**Expiry caveat:** TED `scope=ACTIVE` is not equivalent to a future submission deadline. The live sample includes notices with deadlines in the past. EventLink must retain exact lot deadlines and rely on expiry handling; never present a past-deadline tender as open.

### Implementation progress — South Africa eTender (1 January 2027)

**Decision:** HOLD — do not implement or activate yet.

The National Treasury portal itself is publicly accessible and states that its downloadable OCDS procurement dataset is CC BY 4.0. However, live probes of the published `GET /api/OCDSReleases` endpoint returned HTTP 400 without `dateFrom`/`dateTo`; requests with the documented date parameters then returned HTTP 500, including the API's own Swagger example date range. This is an operational blocker, not a licence denial. Re-test after the provider restores the API. Do not switch to scraping the HTML portal or bulk-download files as an undocumented workaround.

## Current technical status across the first free/open cohort

| Provider | Connector code | Live API probe | Unit/config tests | Runtime activation (final state) |
|---|---|---|---|---|
| Grants.watch | Implemented | HTTP 200; 10 records; opaque cursor | Passed | Approved; ENABLED; 75 source items projected |
| The Stack | Implemented | HTTP 200; 10 records; 4,199 total; offset pagination | Passed | Approved; ENABLED; 75 jobs projected |
| World Bank Finances One | Implemented | HTTP 200; 5 records; 430,209 total; offset pagination | Passed | Approved; ENABLED; 75 tenders projected |
| TED | Implemented | HTTP 200; 5 records; opaque cursor | Passed | Approved; ENABLED; 75 tenders projected |
| South Africa eTender | Held | HTTP 500 with documented date parameters | Not implemented | Not configured |

The .env.example keys remain null by default. The final local Opportunity Agent .env now binds the four approved source UUIDs to the API, worker and scheduler; that private file retains mode 0600. Connector availability in code does not itself authorize ingestion: each source has a distinct owner-API registration and explicit approval of exact scopes and policy reference/version.

## Cross-project Akin integration and classification

The four implemented providers now carry explicit collection markers consumed by the existing Opportunity Relevance Policy:

- The Stack: `collection=remote_jobs` → `JOB`.
- World Bank and TED: `collection=tenders` → `TENDER`.
- Grants.watch: `collection=funding_calls`; narrow title categories are retained where explicit, otherwise the policy falls back to `OTHER_FUNDING` rather than `UNCLASSIFIED`.

World Bank and TED `TENDER` category assertions are marked `INFERRED` with named deterministic rules and dataset/notice-type evidence. The Stack `JOB` category is similarly inferred from the API's job-listing record type. Grants.watch preserves its application URL as an explicit assertion and its published size text as award amount metadata; it does not invent eligibility or funding coverage when the source has no such fields.

EventLink's Akin mapping was updated to preserve the four provider names, use the funder/employer/buyer as the displayed agency where available, and carry the API-provided attribution through the result. The Stack, World Bank and TED records are classified from their source collection markers rather than title guesses alone.

Additional verification:

- Opportunity Agent connector/configuration/classification tests: 62 passed.
- EventLink `backend/tests/test_agent_service.py`: 125 passed, including the new provider/agency/attribution mapping tests.
- Ruff checks passed for all touched Opportunity Agent files. EventLink test module passed; no full-repository lint claim is made.

Final regression pass for this implementation batch:

- Opportunity Agent connector/configuration/classification tests: 62 passed.
- Opportunity Agent source-task and bootstrap tests: 61 passed (including updated exact extractor-registry expectations for the four new connector IDs).
- EventLink Akin service tests: 125 passed.
- `docker compose config --quiet` and `git diff --check` passed.
- API `/health/ready` remains ready. Services were not restarted.
- Private `.env` bindings for all four new providers remain unset (`null` defaults in Compose). No source was ingested.

## Owner-governance and Akin display preparation — 1 January 2027

Official provider policy pages were rechecked on 1 January 2027 before preparing source approvals:

- Grants.watch's current Funding API page states that public v2 JSON reads require no API key, the registry data is CC BY 4.0, and reuse requires credit and a link. It expressly excludes original source-page text from public record exports and says funder pages and quoted source text retain their own terms. EventLink's connector stays within normalized registry fields, with the original links retained only as links. https://grants.watch/data
- The Stack's current developer guide describes the public `jobs_public` endpoint as read-only, free for commercial projects, and limited to active jobs. Its required terms are to place a followed “Jobs from The Stack” link beside the jobs, link each job to its Stack page, route applications to the employer `job_url`, and keep to about one request per second with caching. https://jobs.trythestack.co/developers/docs/quickstart
- Finances One's current DS00979 dataset page identifies the Procurement Notice dataset as World Bank Group-provided and labels it CC BY 4.0. The platform's terms separately warn that third-party-contributed data may have different terms. The connector is therefore limited to the identified World Bank dataset fields and does not fetch or reproduce linked procurement documents or attachments. https://financesone.worldbank.org/d/DS00979 and https://financesone.worldbank.org/terms
- TED's current legal notice permits free commercial and non-commercial reuse of procurement notices published in the Supplement to the Official Journal unless otherwise noted. Its SIMAP metadata is CC0; third-party works and identifiable-person rights may still require separate clearance. EventLink limits the connector to published structured notice fields and excludes logos, attachments, bulk XML/PDF downloads, and unnecessary personal contact details. https://ted.europa.eu/en/legal-notice and https://docs.ted.europa.eu/api/latest/search.html

Akin's EventLink result contract now keeps The Stack's two destinations separate:

- `publication_url` always opens the canonical listing page on `jobs.trythestack.co`.
- `application_url` is sourced only from The Stack's employer `job_url`, and is displayed as a distinct “Candidater auprès de l’employeur” action.
- The exact provider credit is rendered as a followed, clickable “Jobs from The Stack” link adjacent to the job details. It is not substituted with a source-host label.
- Other governed catalogue providers now retain their own provider attribution in the expanded Akin card. Transient Web leads keep their existing discovery/source notices without repeating the attribution string in the detail warning.

Current focused verification:

- Four dedicated provider connector tests: 12 passed.
- Four source-configuration binding tests: 4 passed.
- EventLink Akin service tests: 125 passed, including The Stack employer URL preservation.
- Flutter Akin model, Akin screen and opportunity-card suites: 27 passed, including the separate listing/application destinations and clickable followed credit.
- Flutter analyzer: no errors or warnings; 8 informational lints remain (format/style/deprecation hints in the selected files).
- The selected Dart files pass `dart format --output=none --set-exit-if-changed`; `git diff --check` is clean.

The governance registry was read through the authenticated owner API and contained no entries matching these four source names at the time of the check. A source registration request for Grants.watch is staged for the owner to execute through the protected review panel; its result must be read back before any subsequent source is registered. No approval, runtime binding, service restart, ingestion, commit, push or merge is recorded here.

## Final owner approval, activation and ingestion — 1 January 2027

This section supersedes the earlier preparation checkpoint above (which recorded that registrations and runtime bindings were still pending). All four implemented providers have now completed the owner-governance, runtime activation and first ingestion path.

### Approved source records

| Provider | Source UUID | Governance | Operational state | Policy reference / version |
|---|---|---|---|---|
| Grants.watch Funding API v2 | 01a2cee2-1301-71ff-a400-27bdf6674008 | APPROVED v2 | ENABLED | https://grants.watch/data / grants-watch-funding-cc-by-4.0-2027-01-01 |
| The Stack Jobs API | 01a2cee2-d0c4-73dd-af64-e6787aa13925 | APPROVED v2 | ENABLED | https://jobs.trythestack.co/developers/docs/quickstart / the-stack-free-commercial-api-2027-01-01 |
| World Bank Group — Finances One Procurement Notice | 01a2cee2-d0dd-712e-b4b8-0862bf600027 | APPROVED v2 | ENABLED | https://financesone.worldbank.org/d/DS00979 / world-bank-procurement-cc-by-4.0-2027-01-01 |
| TED — Tenders Electronic Daily Search API v3 | 01a2cee2-d0f7-76d2-9115-a7adf3c799e7 | APPROVED v2 | ENABLED | https://ted.europa.eu/en/legal-notice / ted-public-notices-reuse-2027-01-01 |

Each approval authorizes the same five purpose-bound OFFICIAL_API uses for application/json: CHECK_HEALTH (source_health_monitoring) and DISCOVER, STORE_CONTENT, ANALYZE_CONTENT, REDISTRIBUTE_CONTENT (opportunity_discovery). approved_hosts is empty because these adapters call their fixed official APIs and do not crawl linked pages. Each source has review_due_at=2027-03-31T23:59:59Z. No page text, employer page, tender attachment, third-party media or bulk TED XML/PDF is enabled by these approvals.

### Runtime and first persisted cohort

The .env.example keys remain null by default. The final local Opportunity Agent .env now binds the four approved source UUIDs using typed SOURCE_CONNECTOR_* JSON settings. Compose passes the same IDs to api, worker and scheduler; docker compose config --quiet passes. The private .env file retains mode 0600; no API credential or bearer token was added for these four providers.

The connector health preflight succeeded for all four and the owner registry records each as ENABLED. Scheduled source discovery jobs and controlled replays completed with succeeded job status. Current PostgreSQL read-only verification found:

| Provider | Persisted Source Items | Current-version assertion batches | Canonical links | Current canonical category |
|---|---:|---:|---:|---|
| Grants.watch | 75 | 75 | 75 | 75 funding-call categories (COMPETITION, FELLOWSHIP, OTHER_FUNDING, etc.) |
| The Stack | 75 | 75 | 75 | 75 JOB |
| World Bank Finances One | 75 | 75 | 75 | 75 TENDER |
| TED | 75 | 75 | 75 | 75 TENDER |

The verified cohort contains no UNCLASSIFIED item and no current canonical record marked EXPIRED. All 75 The Stack records retain a distinct employer application URL in the canonical opportunity; the publication URL remains the The Stack listing URL. The Flutter card presents those as separate actions and displays the followed “Jobs from The Stack” credit adjacent to the job details.

### Integration fixes found during real ingestion

The first real worker run exposed an incomplete projector allowlist. The four connector IDs were added to the common source-item projector and guarded with parametrized tests. Live extraction then exposed that Grants.watch returns eligibility as a string array; its deterministic extractor now normalizes that to the shared description string. Because the prior attempt had already persisted v1 assertions, the Grants.watch analyzer was deliberately bumped to grants-watch-registry-metadata-v2 rather than rewriting an immutable assertion batch under the old version.

A further classification review found that the canonical relevance policy did not map the new connector identities to their governed collections. It now maps The Stack to remote_jobs, World Bank and TED to tenders, and Grants.watch to funding_calls. The policy records a collection-specific classification explanation for tender and funding-call decisions. Existing title/category rules remain in effect for narrower Grants.watch types; the collection fallback is OTHER_FUNDING, not a guessed scholarship or fellowship.

The existing The Stack, World Bank and TED source items that no longer appeared in the current provider pages were re-extracted and reprojected using the existing SourceConnectorTaskService extraction path. This path still evaluates the approved ANALYZE_CONTENT use before persisting assertions and invoking the canonical projector; no direct SQL category update was used. The scheduler was paused only during that bounded replay and has since been restarted.

### Final regression and service verification

- Focused Opportunity Agent regression suite (relevance policy, canonical projector, source connector task service, four connector tests and Grants.watch extractor): 119 passed.
- Ruff checks: passed for all five changed implementation/test files; Ruff format check: all five already formatted.
- EventLink Akin backend service tests: 125 passed (provider display, organizer, attribution and The Stack employer application URL mapping).
- Flutter Akin model/screen/opportunity-card tests: 27 passed (including the distinct Stack listing/application actions and followed provider-credit link).
- docker compose config --quiet and git diff --check: passed.
- Final container state: api, worker, scheduler, postgres and rabbitmq all running and healthy; API /health/ready returns {"status":"ready"}.
- The scheduler is active again with health and discovery jobs for all four approved source IDs.

South Africa eTender remains on HOLD and is not configured: the documented public API probe returned HTTP 500, and there is no scraping fallback. No commit, push or merge was performed.


## Pre-PR review follow-up — 1 January 2027

The branch review found and corrected one worker-registration omission: the scheduler already declared the Himalayas status actor, but the Dramatiq worker entry point did not import/export it. The worker entry point now includes `sync_himalayas_listing_statuses`; the rebuilt worker container confirms the actor is registered and exported. The actor is included in `worker.__all__`.

Final validation after that correction:
- Full Opportunity Agent unit suite: **1,817 passed**.
- Ruff check across `backend/src` and `backend/tests`: passed.
- Ruff format check across `backend/src` and `backend/tests`: 634 files already formatted.
- Alembic graph has one head, `0034_himalayas_listing_status_tracking`; the local database is migrated to that same revision.
- Compose configuration and `git diff --check`: passed.
- Runtime services remain healthy and the API readiness endpoint remains ready.

The Opportunity Agent worktree is still a broad, uncommitted multi-provider/infrastructure change set (including earlier ANPE, edX, Jobicy, Himalayas, JubaJobs, LeBoursier, Opportunities for Africans and Remote OK work alongside the four providers above). It should be described as a governed multi-source ingestion and lifecycle integration, not as an ANPE-only change.

No commit, push, merge or pull request was created during this review.
