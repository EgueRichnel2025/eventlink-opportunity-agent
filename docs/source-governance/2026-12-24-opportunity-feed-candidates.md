# Opportunity source expansion: feed assessment

**Assessment date:** 2026-12-24  
**Status:** research only; no source registered, approved, or ingested

## Candidate feeds

The existing `RssFeedConnector` was exercised from the worker container using read-only discovery requests. Both feeds returned HTTP 200, declared `application/rss+xml`, passed the connector's health check, and produced normalized `SourceItem` values. The test used temporary in-memory source IDs and did not write to PostgreSQL.

| Candidate | Feed URL | Live check | First-page sample | Assessment |
|---|---|---:|---|---|
| Opportunity Desk | `https://opportunitydesk.org/feed/` | HTTP 200; 13,690 bytes | 8 items parsed; newest item dated 2026-12-24 03:47 UTC | Broad international scholarships, fellowships, grants, bootcamps, prizes and internships; candidate for review |
| Opportunities for Africans | `https://www.opportunitiesforafricans.com/feed/` | HTTP 200; 20,193 bytes | 8 items parsed; newest item dated 2026-12-23 17:24 UTC | Africa-oriented scholarships, competitions, internships and youth programmes; candidate for review |

Recent sample titles demonstrate relevant coverage but are not eligibility guarantees: Youth Ambassadors U.S.A. Program 2027, QS ImpACT Awards 2027, UNIDIR Women in AI Bootcamp 2027, the Paradigm Initiative PIN@20 Essay Competition, and several country-specific graduate programmes.

The two feeds overlap. The sample included the UNIDIR Women in AI Bootcamp 2027, UNESCO Prize for Global Citizenship Education 2027, and Sasol Women in Mining Incubator Programme 2027 in both feeds. Cross-source identity resolution is therefore required before exposing these as distinct user-facing opportunities.

## Governance and content-use findings

These are third-party aggregators, not the original funding providers. Their items must be treated as leads only. Before displaying an opportunity as verified, a later workflow must resolve and check the original provider page, application link, deadline, eligible countries, study/career level, and funding conditions.

- Opportunity Desk's `/robots.txt` describes `search`, `ai-input`, and `ai-train` content signals, but does not publish a yes/no signal for any of them. Its own text says an omitted signal neither grants nor restricts permission through that signal. The obvious `/terms-and-conditions/` and `/terms-of-use/` paths returned 404 during this assessment. No AI-processing or content-reuse permission is inferred.
- Opportunities for Africans' `/robots.txt` has an empty `Disallow` for all user agents, but that is a crawl instruction, not a copyright licence or an explicit AI-processing grant. The obvious `/terms-and-conditions/` and `/terms-of-use/` paths returned 404 during this assessment. No AI-processing or content-reuse permission is inferred.
- Keep both sources unregistered or in `REVIEW_REQUIRED` until an authorized owner reviews their terms, content reuse, storage, AI-processing, attribution, and source-linking conditions. Do not infer approval from HTTP 200 or RSS availability.

## Implementation status — 2026-12-24

The generic RSS processing path has now been implemented and deployed, but the candidate feeds remain unregistered and inactive.

- `RssOpportunityMetadataExtractor` creates source-versioned assertions only from explicit, labelled text. Missing or ambiguous deadlines and eligibility remain missing; an aggregator's author label is not treated as the opportunity organizer.
- The RSS parser preserves an HTML anchor as an application link only when its visible label says `Apply`, `Application`, or `Submit`. Generic `Learn more` links are not promoted to application links. A link found in an aggregator item is still a lead, not proof that the destination is the organizer's official application endpoint.
- The shared worker pipeline now runs RSS and Grants.gov items through governed assertion extraction, canonical projection, candidate retrieval, and evidence-backed identity evaluation. A discovery cursor is advanced only after post-ingestion processing succeeds.
- Canonical opportunity snapshots now store an application deadline and application URL. Alembic migration `0010_application_fields` adds those fields to `canonical_opportunity_versions`.
- RSS items whose titles remain unclassified do not create canonical candidates. Other RSS candidates remain in the `CANDIDATE` lifecycle state; no user-facing publication or automatic merge is performed.
- Cross-source overlap is handled through match-candidate retrieval and evidence-backed `SAME`/`DISTINCT` evaluation. This records identity decisions but does not merge canonical opportunity aggregates automatically.
- Validation completed: 526 unit tests passed, 8 PostgreSQL integration tests passed against the dedicated `eventlink_test` database, Ruff passed, and Pyright reported 0 errors, 0 warnings, and 0 informational messages.
- The production database is at Alembic revision `0010_application_fields`; the API is healthy and the worker and scheduler are running the rebuilt image.
- The effective RSS connector configuration is empty (`0` feeds) in both API and worker. No candidate feed was registered, approved, queried by the deployed scheduler, or ingested.

## Official-provider page inspection — 2026-12-24

A first read-only inspection adapter now exists at `integrations/official_opportunity_page_fetcher.py`. It accepts one candidate HTTPS URL and returns a bounded page snapshot containing the requested/final URL, HTTP status, content type, fetch timestamp, title, meta description, visible text, and visible HTTP(S) links. It strips script/style/template/noscript/SVG content, caps response bytes and extracted text, limits link extraction, and does not follow redirects. Non-HTML responses, non-200 statuses, oversized bodies, local hostnames, non-public IP literals, credentials, non-standard ports, and non-HTTPS URLs are rejected.

This is deliberately an inspection primitive, **not an official-provider verification decision**. It does not yet establish that the domain belongs to the named organizer, validate an application endpoint, parse/compare deadlines, determine Benin or other country eligibility, classify education/career level, or confirm funding terms. It does not persist page content or create assertions. A human/review workflow must resolve redirects and review destination domains explicitly.

Security boundary: page requests reject obvious local hostnames, non-public IP literals, credentials, non-standard ports, and redirects are disabled. Extracted anchor destinations are independently filtered: only HTTP(S) URLs without embedded credentials, non-standard ports, local hostnames, or non-public IP literals are retained. This is a safe-observation filter, not an allowlist or proof that a destination belongs to the organizer; third-party application forms remain unverified leads. The `OfficialPageSnapshot.is_same_host_destination` helper compares exact hostnames only: subdomains and deceptive suffixes do not match. It reports a URL relationship, not proof of domain ownership or application authenticity. Application-level validation alone cannot prevent DNS rebinding or every private-address resolution. Production deployment must enforce outbound egress controls (public IP destinations only) at the network layer. The adapter sends bounded GET requests only and has no browser/JavaScript execution.

Offline tests cover page parsing, safe and unsafe link extraction, script suppression, redirects, MIME type, response-size limits, and unsafe page URL rejection. The current local tree passed 561 tests, including all 8 PostgreSQL integration tests against a fresh isolated `eventlink_agent_test` database; Ruff passed and Pyright reported 0 errors, 0 warnings, and 0 informational messages. The existing `eventlink_test` database was left untouched because it records migration `0011_official_page_reviews`, which is not present in this branch; both the production `eventlink` database and the fresh test database report migration `0010_application_fields`.

## Official-page fact extraction and source comparison — 2026-12-24

A deterministic `OfficialOpportunityFactExtractor` now analyzes an `OfficialPageSnapshot` without browser execution or model inference. It extracts only explicitly labelled statements for seven fields: organizer, application deadline, application URL, eligible countries, eligibility description, study level, and funding description. Each extracted fact retains the exact visible quote, page URL, observation timestamp, and a page-local locator. Unlabelled values remain `MISSING`; multiple distinct labelled values become `CONFLICTING`; a deadline statement that cannot be parsed suppresses a single otherwise parseable date rather than silently choosing it. Application URLs are taken only from explicit Apply/Application/Submit-style anchors and must pass HTTPS URL validation.

`compare_official_page_facts` compares the overlapping RSS and provider-page assessments field by field. Exact normalized matches are recorded as `MATCH`; different explicit deadlines are `CONFLICT`; textual, organizer, eligibility, and application-link differences are `REVIEW_REQUIRED`; absent facts are `UNAVAILABLE`. A conflicting RSS or provider assessment cannot be promoted to a match. The result deliberately has no global `verified` flag and must not be treated as proof that the organizer owns the domain, that a country is eligible, or that funding is guaranteed. In particular, country names are preserved as source text and are not yet mapped to a country ontology or checked against a user's nationality/residence.

This extraction/comparison layer is deterministic and currently in-memory only: it does not persist official-page HTML, create source authorization records, change opportunity lifecycle state, or publish candidates. It is not yet wired into the worker's RSS pipeline. Integrating the fetcher, fact extractor, evidence persistence, human review, and a final publication gate remains a separate step. The candidate feeds remain unregistered and inactive.

Offline tests cover explicit extraction for all seven fields, decimal amounts, multiple and unparseable deadlines, application-link selection, URL mismatch review, missing/conflicting evidence, field-level comparison outcomes, and duplicate-assessment rejection.

## Governed official-page review and durable evidence — 2026-12-24

An application use case, `ReviewOfficialOpportunityPage`, composes the bounded page fetcher, labelled fact extractor, domain comparison service, and review repository. It requires four independent usage-policy approvals before any provider-page network request:

- Official provider: `PUBLIC_WEB_PAGE / FETCH_DETAILS / text/html / opportunity_official_provider_verification`.
- Official provider: `PUBLIC_WEB_PAGE / ANALYZE_CONTENT / text/html / opportunity_official_provider_verification`.
- Official provider: `PUBLIC_WEB_PAGE / STORE_CONTENT / text/html / opportunity_official_provider_verification`.
- RSS aggregator: `PUBLIC_FEED / ANALYZE_CONTENT / application/rss+xml / opportunity_discovery` (or the exact method, MIME type, and purpose bound to that feed).

The STORE_CONTENT approval is mandatory because the workflow retains labelled quotations and extracted facts from the provider page. The current workflow accepts only `text/html` so the fetched MIME type exactly matches all three provider scopes; XHTML and other response types are rejected. All four checks happen before the GET.

The use case loads the exact persisted RSS source-item version, verifies that its source identity and media type match the authorized RSS source, and loads the matching versioned assertion batch. A missing batch, wrong source identity, wrong media type, mismatched configured provider hostname, or denied usage scope stops the workflow. Redirects remain disabled. The provider source ID and exact expected hostname must come from trusted, reviewed application configuration; HTTP availability alone does not prove domain ownership.

The review record is appended to `official_opportunity_page_reviews` (Alembic migration `0011_official_page_reviews`). It retains both source IDs, the exact RSS item/version and analyzer tuple, provider URL/hostname and fetch metadata, explicit provider fact values and quotations, and field-level comparison statuses/reasons. It deliberately does not store the raw HTML, the page's full visible text, or duplicate RSS values; those remain traceable through the existing assertion batch. The record is append-only and does not change canonical opportunity status or publish a candidate.

Offline tests cover the four governance preflights, denial of any one scope before network access, RSS item/source/content-type binding, hostname validation, domain invariants, JSONB serialization, repository flush, transaction commit/rollback, PostgreSQL DDL/FK/index generation, and the HTTP request boundary.

The workflow is exposed through an owner-authenticated endpoint: `POST /api/v1/admin/opportunity-page-reviews`. It accepts only `rss_source_id`, `source_item_id`, `source_item_version`, and `provider_page_url`. The caller cannot provide an official source ID, expected hostname, content type, governance purpose, or analyzer versions. The official source ID and hostname are resolved only from the operator-managed `OFFICIAL_OPPORTUNITY_PROVIDERS` JSON allowlist; the RSS source ID and MIME type are resolved from `SOURCE_CONNECTOR_RSS_FEEDS`. A request for an unlisted provider hostname or unconfigured RSS source is rejected before the review service is invoked. The authenticated actor must match the configured project owner, and the four source-use approvals still have to pass inside the application use case.

Example provider allowlist entry (only after the source has been registered and the domain independently reviewed):

```json
OFFICIAL_OPPORTUNITY_PROVIDERS=[{"source_id":"<registered-official-source-uuid>","hostname":"funder.example.org"}]
```

Migration `0011_official_page_reviews` has **not** been applied to the production database in this step. No official provider or RSS source was registered or approved; no official page was fetched and no review rows were written. Both candidate RSS feeds remain disabled. Human review and independent domain-ownership validation remain required.

## Remaining requirements before activating these feeds

1. Verify rights for discovery, storage, and AI processing with an authorized source owner. Register each source through the authenticated governance workflow; registration alone must leave it `REVIEW_REQUIRED`.
2. Approve only the required scope: `PUBLIC_FEED / DISCOVER / application/rss+xml / opportunity_discovery`, `PUBLIC_FEED / STORE_CONTENT / application/rss+xml / opportunity_discovery`, and a separately reviewed `PUBLIC_FEED / ANALYZE_CONTENT / application/rss+xml / opportunity_discovery`. Add `PUBLIC_FEED / CHECK_HEALTH / application/rss+xml / source_health_monitoring` only when scheduled health probes are intended.
3. Add source-owner/domain-ownership review, validate application endpoints against provider-owned destinations, map eligible countries to a controlled country vocabulary, and confirm study/career level and funding conditions before any user-facing verification decision. A background actor must remain a separate, explicitly approved workflow.
4. Keep unparseable, missing, or conflicting facts unknown; do not turn an aggregator headline into an eligibility determination.
5. Run a bounded pilot only after governance approval (one feed page per source). Compare persisted counts, cross-source candidate rates, deadline parsing, and the proportion of leads whose original provider/application pages can be verified before increasing limits.

## Other candidates not selected

- The European Commission Funding & Tenders RSS endpoint `https://ec.europa.eu/info/funding-tenders/opportunities/data/referenceData/grantTenders-rss.xml` returned HTTP 200, but the first five entries parsed by the connector were dated 2024-07-10 through 2024-07-29; the response also advertised `Last-Modified: 2024-08-08`. Do not activate this RSS feed as a current-opportunity source. A subsequent direct test of the Commission's public REST search API is documented below; the API is now a supported connector candidate, subject to the same source-governance gate.
- The African Development Bank publishes official RSS feeds, including project procurement notices at `https://www.afdb.org/en/projects-and-operations/procurement.xml`. Requests from the connected PC received HTTP 403 Cloudflare challenge pages for the RSS page and feed; do not attempt to bypass that challenge. Revisit only if the Bank provides an accessible supported endpoint or an explicitly permitted access route.

## Operational boundary

This assessment made public GET requests and in-memory parsing only. It did not create source authorization records, change `.env`, enqueue jobs, write source items, or alter the Grants.gov scheduler. Existing Grants.gov collection remains unchanged.


## European Commission Funding & Tenders public Search API — 2026-12-27 retest

The earlier REST API timeout observation above was superseded by a successful, bounded retest from the connected laptop on 2026-12-27. The official public endpoint is `POST https://api.tech.ec.europa.eu/search-api/prod/rest/search?apiKey=SEDIA`; the Commission's API documentation describes this Search API, its multipart form-data contract, the type/status filters, and the multilingual `languages` field. A request with the correct per-part JSON MIME types returned HTTP 200 and JSON results in under two seconds. The public `SEDIA` key is part of the documented endpoint; no account secret or paid search service is required.

The official portal's sample filter identifies call-for-tenders separately (`type=0`), documents the grants-and-tenders type set (`0`, `1`, `2`, `8`), identifies the open/closed/forthcoming status codes, and recommends constraining `languages` because multilingual indexing can multiply the result count. A second-party API implementation documents type `1` as direct grant topics, type `2` as tenders/external-action calls, and type `8` as cascade-funding calls. The connector therefore deliberately selects **types `1` and `8` only**; procurement tenders and external-action tenders are excluded from this student/grant discovery feed. It requests only status codes `31094501` and `31094502` and omits `31094503` (closed calls). Every query also pins `DATASOURCE=SEDIA`.

`EUFundingTendersApiConnector` is now implemented with:

- fixed official HTTPS endpoint; multipart POST with JSON content type on each JSON part; no redirects, no caller-supplied URL, bounded timeout, response-byte limit, and page size capped at 100;
- full-text keyword search, French/English index selection based on explicit French query markers, and stable cursor fingerprints that include the keyword, language, source scope, filters, and page size;
- strict response validation, official portal-host validation for each topic URL, topic identifier / URL consistency checks, pagination-stall detection, and mapping of 429 / access-denied / upstream failures to source operational states;
- a field allowlist for identifiers, titles, organizer label (when present), action types, programme, call reference, status, language, and opening/deadline dates. Long HTML descriptions and eligibility blocks are not requested or retained;
- `EUFundingTendersMetadataExtractor`, which writes source-versioned assertions and exact JSON-pointer evidence for fields actually present. Applicant eligibility, student eligibility, amounts, cost sharing, and application URL remain missing unless separately established from an approved official-page review;
- worker projection, identity evaluation, maintenance backfill, configuration and Compose environment wiring. The adapter is opt-in and remains absent from the live source allowlist by default.

Content reuse is not inferred from HTTP availability. The Commission's general reuse policy allows reuse of EU-owned website content under CC BY 4.0 unless a specific notice says otherwise; third-party material may require separate rights clearance. The connector retains only a limited metadata allowlist, stores an attribution notice and official topic URL, and flags third-party rights and official-page review as limitations. The source must still be registered and approved by an authorized owner before it can be scheduled. Required approvals are `OFFICIAL_API / DISCOVER / application/json / opportunity_discovery`, `OFFICIAL_API / STORE_CONTENT / application/json / opportunity_discovery`, and `OFFICIAL_API / ANALYZE_CONTENT / application/json / opportunity_discovery`. The lightweight one-result health probe deliberately uses the same `DISCOVER / opportunity_discovery` scope (matching the Grants.gov connector); there is no separate `CHECK_HEALTH` scope in this adapter. The page verifier is separate: `ec.europa.eu` must be explicitly allowlisted as the exact official-provider hostname and the `PUBLIC_WEB_PAGE` review scopes must be approved before any topic page is fetched.

Configuration is intentionally disabled by default. After registration and governance approval, set `SOURCE_CONNECTOR_EU_FUNDING_TENDERS` to an object containing the approved `source_id`, a page size from 1 to 100, and a timeout no greater than 30 seconds. Do not invent a source UUID or flip a `REVIEW_REQUIRED` authorization to `APPROVED` as part of connector deployment. The API, worker and scheduler receive the same optional setting through Compose.

Validation: 18 initial focused tests passed for HTTP contract, pagination, health, URL/type rejection, rate limiting, cursor scoping, evidence extraction, missing eligibility/funding, and source configuration. Additional worker/projection regression tests were added when the connector was wired in. Ruff and format checks were clean at this checkpoint; final combined results are recorded in the implementation log. No source registration/authorization, environment activation, source ingestion, PostgreSQL write, scheduler job, or production deployment was performed in this implementation tranche.
