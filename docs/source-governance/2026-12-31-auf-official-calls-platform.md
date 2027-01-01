# AUF — Appels à propositions, portail officiel

**Review date:** 31 December 2026
**Candidate:** Agence Universitaire de la Francophonie (AUF), public calls platform
**State:** `APPROVED` (version 2); exact host enabled for bounded internal page inspection only
**Access model:** bounded public HTML page inspection for Akin; no general crawler or custom API connector

## Why this source

AUF publishes calls for applications, projects and expressions of interest for students, researchers, member institutions and partners. Its official calls page supports filters by audience, region and call type and links to public detail pages. This is a strong Francophone/African primary source, but each listing must be assessed against the exact beneficiary profile: many AUF calls are limited to a particular country, member institution, professional status or organisation type.

## Verified access surface

- Public calls listing: `https://www.auf.org/appels-a-propositions/`
- Public campaign portal: `https://appels-propositions.auf.org/`
- Public detail pages resolve on the exact host `appels-propositions.auf.org`.
- Public descriptions can be viewed without logging in; account access is required to manage or submit applications.
- The platform's `robots.txt` is available and disallows `/api/`, administrative and infrastructure paths. Do not call its `/api/` routes, inspect internal application calls, or attempt to bypass authentication. The root, public listing and public detail pages are not disallowed by the retrieved rules.
- `/feed/` and `/sitemap.xml` did not return public feeds/sitemaps. No read API has been verified.
- The `www.auf.org` host returned HTTP 403 for robots/feed probes from this environment. Do not include it in the automated inspection allowlist at this stage.

The Opportunity Agent implements a bounded, exact-host `PUBLIC_WEB_PAGE` inspection path. It preflights `FETCH_DETAILS`, `ANALYZE_CONTENT`, and `STORE_CONTENT` for `text/html` / `opportunity_official_provider_verification`, rejects redirects, does not persist raw HTML, and returns only a curated factual-metadata contract to Akin. Use this path; do not build a scraper or a hidden-endpoint client.

## Rights and content handling

The portal's legal notice identifies the AUF as operator and provides a contact address (`appels-propositions@auf.org`) but does not publish a separate general licence for automated extraction or onward redistribution. The platform privacy policy governs personal data; it is not a content licence. The public-page workflow must therefore remain narrow:

- extract only facts necessary to inform a candidate (title, organizer, launch/closing date, timezone, intended audience, eligible geography, programme type, conditions, and official application URL);
- keep extracted assessments for internal verification only until AUF explicitly authorizes user-facing factual summaries;
- if written permission is obtained, limit the user-facing contract to compact facts (organiser, dates, application URL, eligible countries, study level, location, duration, programme/cohort dates and age limits) in EventLink's own words, with AUF attribution and a direct source link;
- do not send source quotations, page titles/descriptions, free-form eligibility/funding/programme prose, requirements, contact text, images, logos, campaign artwork or application documents to users;
- do not copy substantial page text, images, logos, campaign artwork or application documents;
- do not extract information from authenticated application forms or personal accounts;
- do not treat AUF's publication as proof that every user is eligible; preserve explicit exclusions and unknown fields;
- do not automate submissions or contact the AUF on a user's behalf.

If later work needs persistent catalogue ingestion, bulk crawling, media use, or public republication beyond bounded factual summaries, obtain written clarification from AUF first and update the governance scope accordingly.

## Current live-page sample (31 December 2026)

The AUF public listing showed four open calls. Public detail pages demonstrated why eligibility must be read per call:

- `14ème édition de la compétition Femme Francophone Entrepreneure`: closing 10 January 2027 at 23:59 Europe/Paris; targeted at Francophone women entrepreneurs residing in Lebanon.
- `Transformation pédagogique axée sur les scénarios`: closing shown as 18 January 2027 at 00:00 Europe/Paris; open to researchers, teachers, education professionals and institutions worldwide, not a general student scholarship.
- `Défi découvrabilité des contenus francophones en ligne – édition du Maroc`: the listing identifies Morocco and member institutions/students; the detail page must be checked before presenting eligibility.
- `PIMEF – composante professionnelle`: expression of interest for partner companies to form an enterprise network and internship bank, not an individual internship application.

These examples are transient observations, not persisted catalogue records. Always re-fetch the exact detail page before using them in an answer.

## Governance registration

Registered and approved through the authenticated project-owner workflow on 31 December 2026:

- Source ID: `01a2cd44-f17b-71aa-9d11-f1653eda5e98`
- Governance status: `APPROVED`
- Version: `2`
- Approved host: `appels-propositions.auf.org`
- Approved tuples: `PUBLIC_WEB_PAGE / FETCH_DETAILS`, `ANALYZE_CONTENT`, and `STORE_CONTENT`, all `text/html` / `opportunity_official_provider_verification`.
- Review due: `2027-03-31T00:00:00Z`.
- `REDISTRIBUTE_CONTENT`, `DISCOVER`, and `TRANSFER_MEDIA` are not approved.

The legal notice identifies the platform operator and contact but does not state a general licence for automated extraction or onward republication. The existing owner approval is intentionally limited to individual public detail-page inspection and internal analysis. It does not authorize returning extracted facts to end users: `REDISTRIBUTE_CONTENT` remains unapproved. Obtain written permission from AUF and approve the corresponding governance scope before activating user-facing factual summaries. Any broader catalogue distribution, automated crawling, or commercial use requires separate written permission.

Register the source using the project-owner flow only (historical registration request):

`POST /api/v1/admin/sources`

```json
{
  "source_name": "AUF — Appels à propositions (portail officiel)",
  "change_reason": "Register the AUF public calls portal for bounded official-page verification in Akin. Proposed use is restricted to public HTML detail pages on appels-propositions.auf.org, extracting only necessary factual opportunity metadata in our own wording with AUF attribution and exact source links. No hidden API, /api/ route, authenticated application data, full-page copying, media/logo reuse, crawler, automated application or bulk redistribution is authorized."
}
```

Historical pre-approval request body (not the final authority; the approved HTTP 200 response above is authoritative):

```json
{
  "approved_uses": [
    {
      "access_method": "PUBLIC_WEB_PAGE",
      "operation": "FETCH_DETAILS",
      "content_type": "text/html",
      "purpose": "opportunity_official_provider_verification"
    },
    {
      "access_method": "PUBLIC_WEB_PAGE",
      "operation": "ANALYZE_CONTENT",
      "content_type": "text/html",
      "purpose": "opportunity_official_provider_verification"
    },
    {
      "access_method": "PUBLIC_WEB_PAGE",
      "operation": "STORE_CONTENT",
      "content_type": "text/html",
      "purpose": "opportunity_official_provider_verification"
    }
  ],
  "approved_hosts": ["appels-propositions.auf.org"],
  "authoritative_fields": [],
  "policy_reference": "https://appels-propositions.auf.org/mentions-legales",
  "policy_version": "AUF public portal legal notice and robots.txt reviewed 2026-12-31",
  "change_reason": "Owner approval limited to bounded inspection of publicly accessible AUF call-detail HTML pages. Extract factual metadata only, reformulate in our own words, preserve AUF attribution and the exact official page link, do not persist raw page content or media, and never access disallowed /api/ paths or authenticated application data."
}
```

This scope intentionally does not grant `DISCOVER`, `REDISTRIBUTE_CONTENT`, or `TRANSFER_MEDIA`. Tavily remains the separate transient discovery provider. The exact-host inspection endpoint can be used for bounded internal verification, but its results must not be surfaced to users until `REDISTRIBUTE_CONTENT` has been authorized in writing and approved through the source-governance workflow. No bulk redistribution or recurring monitoring is enabled.

## Runtime binding

The exact host mapping is now present in the Opportunity Agent private environment:

```dotenv
OFFICIAL_OPPORTUNITY_PROVIDERS='[{"source_id":"01a2cd44-f17b-71aa-9d11-f1653eda5e98","hostname":"appels-propositions.auf.org"}]'
```

The API service has been recreated with this mapping. The internal inspection endpoint is available for bounded internal verification. EventLink/Akin's user-facing inspection flag remains explicitly `false` because `REDISTRIBUTE_CONTENT` is not approved. No source item or raw page content is persisted by this inspection path.

## Current state

- AUF source: `01a2cd44-f17b-71aa-9d11-f1653eda5e98`, `APPROVED`, version 2; review due 31 March 2027.
- Private Opportunity Agent environment contains the exact host binding; API service was recreated and is healthy.
- Manual internal `POST /api/v1/official-pages/inspect-for-akin` smoke tests returned HTTP 200 for the public AI-in-education call page on 31 December 2026 at 18:08:33 UTC and 18:21:20 UTC.
- The user-facing response contract now excludes page title, page description, quotations, long prose, requirements, contacts and media. It emits only compact, allowlisted factual fields with the exact page URL, fetch timestamp and per-field status.
- The 18:21:20 UTC live response reported two conflicting organizer signals, three conflicting deadline dates (17 January, 19 February and 14 March 2027), an application URL leading to the AUF sign-in flow, and no explicit country eligibility. Akin must show the organizer/deadline as contradictory, label country eligibility as not stated, and call the URL the AUF application portal rather than a direct application form.
- The first successful public-page fetch recorded operational status `ENABLED`, version 1, observed by `akin-official-page-inspection`.
- The extractor correctly left the application deadline and organizer as `conflicting`: it found multiple dates from the call timeline and organizer references that cannot safely be collapsed into one value. Country eligibility, funding, duration and study level remained missing. The application link pointed to the AUF sign-in flow. These fields must not be presented as confirmed.
- The test used one exact detail-page URL; no listing crawl, raw HTML persistence, SourceItem ingestion or media transfer occurred.
- A 29-test focused suite passed, covering page inspection, source governance and API routes; Ruff and formatting checks passed.
- The facts-only response contract is implemented and tested, but user-facing AUF enrichment remains disabled until written AUF permission and an approved `REDISTRIBUTE_CONTENT` scope exist.
- The EventLink private feature flag is explicitly `false`; internal page inspection remains possible. No crawl, scheduled watch, raw HTML storage or media transfer is enabled.
- `REDISTRIBUTE_CONTENT`, `DISCOVER` and `TRANSFER_MEDIA` remain unapproved.
- No commit, push or merge has been performed.
