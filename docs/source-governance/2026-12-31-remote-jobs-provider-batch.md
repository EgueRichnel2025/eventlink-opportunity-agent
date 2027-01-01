# Remote-jobs provider batch — 31 December 2026

## Decision

Initial implementation decision: implement a provider-specific API adapter for Jobicy and a dedicated connector for Remote OK. Neither source could be activated until its individual source-governance record and exact approved scope were present; those gates have since been satisfied for both providers. Jobicy's published fair-use policy permits normal product integrations without a separate provider agreement, but this does not replace EventLink's own source registration, review and operational controls.

## 1. Jobicy — API connector: IMPLEMENTED, APPROVED AND ACTIVATED

- Discovery: GET https://jobicy.com/api/jobs
- Availability checks: GET https://jobicy.com/api/jobs/status?ids=...
- Official integration reference: https://jobicy.com/jobs-rss-feed
- API reference last updated by provider: 26 November 2026.

- Current runtime inventory: operational state ENABLED; 75 Jobicy source-item records were present in the catalogue snapshot on 31 December 2026 (record count is not a count of verified-open listings).
- Public endpoint needs no API key and provides the Jobicy listing URL. Do not use the paid bearer-key workflow: it can return direct ATS links and charge per eligible job.
- Public API pages contain at most 100 records. Use provider-issued nextCursor without interpreting or modifying it. Its lifetime is 24 hours; all search filters must remain unchanged during a traversal. A new traversal is needed for new listings.
- Feed window: jobs published in the last seven days; a listing disappearing from this feed is not evidence that it closed.
- Status verification: batch endpoint accepts at most 100 IDs. Preserve active, closed and unknown distinctly; only an explicit closed result can close an active catalogue record. Unknown must never be relabelled as closed.
- Shared rate limit: 30 requests/second/IP across Jobicy job API endpoints. Follow Retry-After on HTTP 429 and schedule regular synchronization away from the top of the hour.
- Permitted data use according to the published fair-use policy: display, credit, cache, store, retain, redistribute, analyse with AI and create derived summaries/categories/matching outputs. Closed or expired positions must be clearly marked unavailable and excluded from active results.
- Required attribution: visibly credit Jobicy as the original source and link each job to its Jobicy listing URL. Do not represent records as EventLink's own postings.
- Data handling: persist only the fields needed by EventLink; do not persist full HTML descriptions or logo assets by default. Preserve jobGeo verbatim. Do not interpret remote as worldwide or infer eligibility for Benin. expiryDate is a scheduled expiry, not an application deadline. Use the batch status endpoint for confirmed availability.

Required governance scope before activation:
DISCOVER, STORE_CONTENT, ANALYZE_CONTENT, REDISTRIBUTE_CONTENT on the fixed public Jobicy API (application/json), with attribution and original Jobicy links retained.

## 2. Remote OK — public API connector: IMPLEMENTED, APPROVED AND ACTIVATED

- Official public RSS: https://remoteok.com/remote-jobs.rss
- Official FAQ also lists https://remoteok.com/api.
- Provider says feeds are free and unauthenticated. Public job aggregators may share the feed when they credit Remote OK and link every job to its original post.
- A dedicated metadata-only connector now uses the official JSON API: remote-ok-public-jobs-api-v1.
- Full descriptions, logos and external apply URLs are not retained; every record carries the original Remote OK listing URL and attribution notice.
- Governance source ID: 01a2cb9c-b716-7740-ba2d-6159823e27f1, APPROVED revision 2, operational state ENABLED.
- The approved scope is limited to DISCOVER, STORE_CONTENT and REDISTRIBUTE_CONTENT on OFFICIAL_API / application/json / opportunity_discovery; no ANALYZE_CONTENT or model-training permission is assumed.
- Hourly discovery is active. The first successful run persisted 25 records, and Akin returned Remote OK results alongside Jobicy for remote-work searches.

## 3. Other suppliers considered in this batch

| Supplier | Family | Decision | Reason / next step |
|---|---|---|---|
| Adzuna | Jobs API | Candidate for next API batch | API access/key and strict attribution presentation need review before integration. |
| Arbeitnow | Jobs API | Hold | Reuse terms/backlink requirements need explicit clarification for EventLink's commercial and AI workflow. |
| Remotive | Jobs API | Reject for now | Published API terms restrict republishing its jobs to third-party websites. |
| ReliefWeb | Humanitarian jobs, trainings, grants | Hold | API usage terms are non-commercial/personal-use; obtain written permission for EventLink redistribution/derived use. API appname approval is also required. |
| UN Careers | Jobs / official RSS | Hold | UN web terms restrict commercial redistribution; a written agreement is needed. |
| EURAXESS | Research careers / funding | Discovery-only | Review role ownership and reuse rights per publication/provider before choosing a connector. |
| Opportunities for Africans / Africopportunities / Le Boursier | Africa-focused opportunities | Discovery-only | Identify first-party publication owners and obtain explicit reuse scope where terms are not clear. |

## 4. Technical implementation boundary

- Jobicy connector ID: jobicy-public-jobs-api-v1.
- Jobicy category marker: collection=remote_jobs; only this allowlisted provider collection is classified as JOB.
- Source attribution, provider listing ID, employer, geographic eligibility, employment type, seniority, categories, excerpt, publication/expiry metadata and salary fields are retained as structured source metadata.
- Deterministic assertions currently cover title, provider identifier, employer and short excerpt only. Geographic eligibility, salary and scheduled expiry are not silently remapped into applicant eligibility, funding, or application deadlines.
- Jobicy cursor continuation is persisted in source_discovery_cursors.next_cursor_token, using a compare-and-swap against both numeric offset and the previously stored token. Offset-based providers remain compatible.
- No source identifier is fabricated and no provider is enabled by placing a placeholder ID in .env. Activation happens only after a real source-governance record is approved for the exact endpoint, method, data type, purpose and operations.
- Remote OK was still a reviewed candidate at the time of the initial provider-batch assessment; it was subsequently registered, approved and activated. See 2026-12-31-remote-ok-public-api.md, Activation record.

## References reviewed on 31 December 2026

- Jobicy developer documentation: https://jobicy.com/jobs-rss-feed
- Jobicy fair-use policy embedded in the developer documentation (display, attribution, retention, AI analysis, no separate approval for normal integrations, API limits and status synchronization).
- Remote OK official FAQ: https://www.remoteok.com/faq (Feeds & sponsorship).
- Adzuna developer/API and attribution information: https://developer.adzuna.com/
- Arbeitnow API and terms: https://www.arbeitnow.com/api / https://www.arbeitnow.com/terms
- Remotive API terms: https://remotive.com/remote-jobs/api
- ReliefWeb API / terms: https://apidoc.reliefweb.int/ / https://reliefweb.int/terms-conditions
- UN Careers terms: https://careers.un.org/ and United Nations website terms.
