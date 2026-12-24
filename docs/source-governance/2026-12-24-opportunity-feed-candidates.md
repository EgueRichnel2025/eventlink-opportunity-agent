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

## Integration requirements

The generic RSS connector already supports these endpoints; no new network adapter is required for the feed format. However, the current RSS worker path only normalizes and persists `SourceItem` records. `SourceConnectorTaskService._extract_grants_gov_assertions` deliberately processes only `grants-gov-api-v1`; RSS items do not yet enter canonical opportunity projection or evidence-backed matching.

Before activating these feeds in production:

1. Register each source through the authenticated source-governance workflow; registration alone must leave it `REVIEW_REQUIRED`.
2. Obtain explicit approval for the narrow uses required by the feed workflow: `PUBLIC_FEED / DISCOVER / application/rss+xml / opportunity_discovery` and `PUBLIC_FEED / STORE_CONTENT / application/rss+xml / opportunity_discovery`. Add `PUBLIC_FEED / CHECK_HEALTH / application/rss+xml / source_health_monitoring` only if scheduled feed health probes are enabled. Do not add `ANALYZE_CONTENT` until a dedicated extraction use and its data rights have been reviewed.
3. Implement and test a generic RSS opportunity extraction/projection path before claiming RSS publications are searchable canonical opportunities. Keep source article URLs as provenance and resolve the original provider URL separately.
4. Add cross-source deduplication and eligibility/deadline validation. Treat uncertain or missing fields as unknown, not as positive eligibility claims.
5. Run a bounded pilot (one feed page per source), compare stored counts, duplicate rates, deadline parsing, and source links, then decide whether to increase limits.

## Other candidates not selected

- The European Commission Funding & Tenders RSS endpoint `https://ec.europa.eu/info/funding-tenders/opportunities/data/referenceData/grantTenders-rss.xml` returned HTTP 200, but the first five entries parsed by the connector were dated 2024-07-10 through 2024-07-29; the response also advertised `Last-Modified: 2024-08-08`. Do not activate this feed as a current-opportunity source. The Commission documents a public REST search API, but test requests to `api.tech.ec.europa.eu` timed out from the connected PC (POST read timeout around 22 seconds; GET timeout at 15 seconds). Revisit only after a reliable endpoint test.
- The African Development Bank publishes official RSS feeds, including project procurement notices at `https://www.afdb.org/en/projects-and-operations/procurement.xml`. Requests from the connected PC received HTTP 403 Cloudflare challenge pages for the RSS page and feed; do not attempt to bypass that challenge. Revisit only if the Bank provides an accessible supported endpoint or an explicitly permitted access route.

## Operational boundary

This assessment made public GET requests and in-memory parsing only. It did not create source authorization records, change `.env`, enqueue jobs, write source items, or alter the Grants.gov scheduler. Existing Grants.gov collection remains unchanged.
