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

## Remaining requirements before activating these feeds

1. Verify rights for discovery, storage, and AI processing with an authorized source owner. Register each source through the authenticated governance workflow; registration alone must leave it `REVIEW_REQUIRED`.
2. Approve only the required scope: `PUBLIC_FEED / DISCOVER / application/rss+xml / opportunity_discovery`, `PUBLIC_FEED / STORE_CONTENT / application/rss+xml / opportunity_discovery`, and a separately reviewed `PUBLIC_FEED / ANALYZE_CONTENT / application/rss+xml / opportunity_discovery`. Add `PUBLIC_FEED / CHECK_HEALTH / application/rss+xml / source_health_monitoring` only when scheduled health probes are intended.
3. Add an official-provider verification step before treating an aggregator lead as verified. Resolve the original organizer page and confirm the application URL, deadline, eligible countries, study/career level, and funding conditions. The current RSS extractor does not fetch or independently verify those official pages.
4. Keep unparseable, missing, or conflicting facts unknown; do not turn an aggregator headline into an eligibility determination.
5. Run a bounded pilot only after governance approval (one feed page per source). Compare persisted counts, cross-source candidate rates, deadline parsing, and the proportion of leads whose original provider/application pages can be verified before increasing limits.

## Other candidates not selected

- The European Commission Funding & Tenders RSS endpoint `https://ec.europa.eu/info/funding-tenders/opportunities/data/referenceData/grantTenders-rss.xml` returned HTTP 200, but the first five entries parsed by the connector were dated 2024-07-10 through 2024-07-29; the response also advertised `Last-Modified: 2024-08-08`. Do not activate this feed as a current-opportunity source. The Commission documents a public REST search API, but test requests to `api.tech.ec.europa.eu` timed out from the connected PC (POST read timeout around 22 seconds; GET timeout at 15 seconds). Revisit only after a reliable endpoint test.
- The African Development Bank publishes official RSS feeds, including project procurement notices at `https://www.afdb.org/en/projects-and-operations/procurement.xml`. Requests from the connected PC received HTTP 403 Cloudflare challenge pages for the RSS page and feed; do not attempt to bypass that challenge. Revisit only if the Bank provides an accessible supported endpoint or an explicitly permitted access route.

## Operational boundary

This assessment made public GET requests and in-memory parsing only. It did not create source authorization records, change `.env`, enqueue jobs, write source items, or alter the Grants.gov scheduler. Existing Grants.gov collection remains unchanged.
