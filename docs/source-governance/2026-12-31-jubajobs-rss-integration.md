# JubaJobs — partner RSS integration

**Review date:** 31 December 2026
**Code state:** IMPLEMENTED LOCALLY / TESTED
**Governance state:** NOT YET REGISTERED OR APPROVED
**Runtime state:** NOT CONFIGURED / NOT INGESTING

## Provider access and permitted presentation

JubaJobs publishes three first-party RSS feeds on its official partner page:

- Jobs: `https://jubajobs.com/feed/jobs`
- Tenders: `https://jubajobs.com/feed/tenders`
- Scholarships and training: `https://jubajobs.com/feed/opportunities`

The provider says these feeds are free for universities, youth groups, churches,
radio stations and other sites; feeds update every 15 minutes. Its explicit
condition is to link each displayed listing back to JubaJobs. Contact published
for partnership questions: `info@jubajobs.com`.

The homepage and job pages describe JubaJobs as a South-Sudan-focused jobs and
opportunities service, with remote/global listings also present. This is not a
country-eligibility guarantee. EventLink must not imply that a Juba-based role,
South-Sudanese vacancy, scholarship or tender is open to a Beninese applicant.
Eligibility and any international/remote availability remain unconfirmed unless
the listing states them. Most listings are gathered from original adverts, so
users should verify conditions and application routes against the original
organizer as well as the JubaJobs listing.

## Connector implementation

Three distinct connector IDs and source identities prevent the feeds from being
conflated:

- `jubajobs-jobs-rss-v1`
- `jubajobs-tenders-rss-v1`
- `jubajobs-opportunities-rss-v1`

All use the existing bounded RSS 2.0 transport with HTTPS, redirect refusal,
public-network DNS validation, a 12-second default timeout and a 2 MiB response
limit. Listing permalinks are restricted to `jubajobs.com` and `www.jubajobs.com`.
External application URLs and attachments are not followed.

Stored compact metadata includes provider name, feed family, category, JubaJobs
permalink, an explicit attribution notice, limited description excerpt, location
where the feed layout supports it, and an explicitly labelled `Closes YYYY-MM-DD`
date. RSS publication dates are never treated as application deadlines. Jobs,
tenders and opportunity listings have separate identities and source IDs.

The deterministic extractor asserts the title, category, visible feed text,
and the close date only when the RSS text explicitly labels it. It does not infer
nationality eligibility, individual applicant eligibility, funding, organizer
for scholarship/training listings, or application URLs. Tenders are classified
separately as `TENDER`; they are not jobs or scholarships. The opportunities
feed categories drive scholarship, internship, fellowship, competition and
training labels only where the category or title supports them.

Every persisted item carries:

`Source : JubaJobs. Cette annonce provient du flux partenaire JubaJobs ; consultez la fiche JubaJobs pour les détails et la candidature.`

## Internal governance required before enabling

The provider's feed permission is not an internal EventLink source approval.
Register and review three separate records using the authenticated owner API;
keep each in `REVIEW_REQUIRED` until the owner approves the exact use scope.
Proposed tuples, per feed:

- `PUBLIC_FEED / CHECK_HEALTH / application/rss+xml / source_health_monitoring`
- `PUBLIC_FEED / DISCOVER / application/rss+xml / opportunity_discovery`
- `PUBLIC_FEED / STORE_CONTENT / application/rss+xml / opportunity_discovery`
- `PUBLIC_FEED / ANALYZE_CONTENT / application/rss+xml / opportunity_discovery`
- `PUBLIC_FEED / REDISTRIBUTE_CONTENT / application/rss+xml / opportunity_discovery`

`ANALYZE_CONTENT` here is limited to deterministic extraction/classification of
feed-provided title, category, excerpt and an explicit close-date label. It does
not authorize generative rewriting, model training, full-page extraction or
analysis of external original adverts. Do not approve `TRANSFER_MEDIA`.
Keep visible attribution and link each displayed result to its JubaJobs page.

Registration endpoint: `POST /api/v1/admin/sources` with a source name and a
change reason. Approval endpoint: `POST /api/v1/admin/sources/{source_id}/approve`
with the exact tuples above, the official partner-page URL as `policy_reference`,
`policy_version` `jubajobs-partner-rss-2026-12-31`, and the owner decision reason.
The owner must use a valid authenticated ZITADEL user token; the internal
Opportunity Catalog service token is not an owner credential. Do not bypass this
workflow by inserting source records directly into PostgreSQL.

## Activation configuration

After all three real source IDs have been registered and explicitly approved,
set the private deployment variable `SOURCE_CONNECTOR_JUBAJOBS_FEEDS` to a JSON
array with one object per feed, for example:

```json
[
  {"source_id":"<approved-jobs-source-uuid>","feed_type":"jobs"},
  {"source_id":"<approved-tenders-source-uuid>","feed_type":"tenders"},
  {"source_id":"<approved-opportunities-source-uuid>","feed_type":"opportunities"}
]
```

The variable is wired into the API, worker and scheduler Compose services. The
API catalog allowlist includes all configured JubaJobs IDs; the scheduler and
worker use the same registry. After approval, configuration and service restart,
run each source's health check and discovery, verify source-item persistence,
assertion batches, canonical projection and Akin display, and confirm attribution
and direct JubaJobs links in the Flutter UI. No source ID or approval may be
fabricated to turn on the feeds.

## Verification on 31 December 2026

- All three live feed URLs returned HTTP 200 with application/rss+xml.
- Full live discovery returned 20 records from each feed (60 total). All 60
  records had valid JubaJobs metadata and the required attribution; zero
  records had malformed metadata or missing attribution.
- Live classification was correct across the observed catalogue: 20 jobs as
  JOB, 20 tenders as TENDER, and 20 opportunities split across COMPETITION,
  SCHOLARSHIP, TRAINING, FELLOWSHIP and INTERNSHIP.
- Focused connector, extractor, generic RSS compatibility, relevance and
  source-configuration tests: 74 passed.
- Combined focused plus projection, worker, API catalogue and bootstrap
  regression suite: 168 passed.
- Ruff checks passed for all touched Opportunity Agent Python files.
- Docker Compose configuration validation passed. No services were restarted
  and no source binding was enabled.
- EventLink Akin service and its new tests passed Python syntax compilation.
  Flutter agent-model tests passed (13 tests). Flutter analyze showed 18
  informational lints only and no errors. The Akin Python test module could
  not be executed here because the system Python environment lacks httpx;
  no dependency was installed as a workaround.
- No JubaJobs source IDs were registered or approved by this change, and
  SOURCE_CONNECTOR_JUBAJOBS_FEEDS is not present in the private deployment
  environment. Persistent collection and live catalogue/Akin display remain
  blocked until an authenticated owner registers and approves the three
  separate source records. The internal catalogue service token is not an
  owner credential; do not bypass the authenticated owner workflow.


## Revalidation on 1 January 2027

- Re-fetched all three first-party RSS URLs: each returned HTTP 200 and a valid
  RSS document with 20 current feed items (60 items total).
- Re-ran the focused Opportunity Agent connector, extractor, configuration,
  relevance, projection, worker-task and catalog API suite: **142 passed**.
- Re-ran Akin's Python service tests in the repository-compatible Python
  environment: **120 passed**. This includes a JubaJobs result-contract test
  proving that the provider, employer, listing URL and attribution survive
  result mapping. The same pass also covers corrected AUF assertions, tender
  category detection and edX's unambiguous enrollment-date fallback.
- Re-ran Flutter's agent_model_test.dart: **14 passed**, including explicit
  JubaJobs provider, attribution and listing-link decoding.
- Flutter analyzer: no errors; seven informational lints remain in the
  inspected model/screen files. Ruff passes for the JubaJobs connector and
  extractor modules and their focused tests.
- The Opportunity Agent API, worker, scheduler, PostgreSQL and RabbitMQ
  containers are healthy. The running Compose configuration still resolves
  SOURCE_CONNECTOR_JUBAJOBS_FEEDS to an empty list; no JubaJobs records have
  been registered or owner-approved. A protected owner route returns HTTP 401
  when called without the owner's Bearer token. No service token or database
  shortcut was used to imitate an owner decision.
- At the time of this pre-activation check, the feeds were still unbound.
  The subsequent owner approval and production activation are recorded below.



## Activation record on 1 January 2027

The project owner completed source registration and approval through the protected
admin API. A duplicate registration sequence produced six source records with
the same three names. The first three records remain REVIEW_REQUIRED; they
were left untouched and are not bound to any connector. Only the three separately
approved records below are configured:

| Feed | Approved source ID | Governance | Operational state |
|---|---|---|---|
| Jobs | 01a2ceaa-67e0-76db-b0b1-dba0929b4211 | APPROVED v2 | ENABLED |
| Tenders | 01a2ceab-5253-7031-8d04-bd7efec8dbdf | APPROVED v2 | ENABLED |
| Opportunities | 01a2ceac-0a7a-7270-950a-baffa01369e8 | APPROVED v2 | ENABLED |

Each approved revision contains exactly five uses:
PUBLIC_FEED/CHECK_HEALTH/application/rss+xml/source_health_monitoring,
PUBLIC_FEED/DISCOVER/application/rss+xml/opportunity_discovery,
PUBLIC_FEED/STORE_CONTENT/application/rss+xml/opportunity_discovery,
PUBLIC_FEED/ANALYZE_CONTENT/application/rss+xml/opportunity_discovery, and
PUBLIC_FEED/REDISTRIBUTE_CONTENT/application/rss+xml/opportunity_discovery.
The policy reference is https://jubajobs.com/partners, policy version
jubajobs-partner-rss-2026-12-31; no media transfer or public-page scraping
was approved.

The private .env variable SOURCE_CONNECTOR_JUBAJOBS_FEEDS is configured
with only those three approved UUIDs for API, worker and scheduler. Compose
validation passed. The current source image was rebuilt from the working tree,
and the API, worker and automation scheduler were recreated. At verification,
all three containers were healthy and API /health/ready returned ready.

Initial technical checks were performed by the worker against all three feeds;
each returned HTTP 200 and the three operational records were set to ENABLED.
Two discovery runs per feed completed successfully in job_runs: the first
manual launch and the scheduler's initial cycle. Both found the same 20 items;
persistence remained idempotent at 20 items per feed:

| Feed | Discovered | Persisted | Required attribution present |
|---|---:|---:|---:|
| Jobs | 20 | 20 | 20/20 |
| Tenders | 20 | 20 | 20/20 |
| Opportunities | 20 | 20 | 20/20 |
| **Total** | **60** | **60** | **60/60** |

All 60 items have versioned field assessments, covering all 60 source items,
and 262 explicit extracted assertions in total (94 jobs, 91 tenders, 77
opportunities). The canonical projection currently links 59 items to 59
candidate opportunities:
20 JOB, 20 TENDER, 4 COMPETITION, 6 FELLOWSHIP, 1 INTERNSHIP,
3 SCHOLARSHIP, and 5 TRAINING. One opportunities-feed item,
Community and Methods Co-ordinator, has only the publisher category
Research and no safe mapping to an existing EventLink opportunity category;
it remains unclassified and is not forced into a job, scholarship or fellowship.

The Opportunity Catalog API was read using its service-to-service bearer token.
Across its 28 pages, all 60 JubaJobs items were found, each with a direct
https://jubajobs.com/listings/... permalink and non-empty attribution.
Akin's actual _fetch_catalog implementation read its configured 20 pages
(1,000 items, partial scan) and found all 60 JubaJobs records. Live Akin
mapping checks confirmed the provider/source label JubaJobs on all 60
records, correct JOB/TENDER/supported opportunity types where classified,
required attribution and direct listing links on all 60 records. Live Akin
searches returned JubaJobs results for WASH jobs (2), public tenders (3),
scholarships (3) and training (10). Flutter's existing opportunity card renders
the provider, publication link and attribution; the JubaJobs model contract
test passes.

The Akin source-discovery integration remains on-demand plus the existing
catalog retrieval flow; no separate JubaJobs web-page crawler or media transfer
was enabled. No Git commit, push or merge was performed. The three extra
REVIEW_REQUIRED duplicates remain in the registry but are not configured.

**Final status: JubaJobs is active, collecting, persisting, extracting,
projecting and available through the governed Opportunity Catalog for Akin.**


## Official references

- Partner feeds and reuse condition: https://jubajobs.com/partners
- JubaJobs home / geographic scope: https://jubajobs.com/
- Current listings and remote-country disclosures: https://jubajobs.com/jobs
- Partner contact: `info@jubajobs.com`
