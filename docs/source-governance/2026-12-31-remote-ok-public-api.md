# Remote OK — public jobs API integration

## Current activation status — 31 December 2026

Remote OK is registered, governance-approved (revision 2), operationally ENABLED, and connected to the Opportunity Agent runtime. The first discovery run succeeded with 25 discovered and 25 persisted records; the authenticated catalogue returned HTTP 200 with all 25 Remote OK records on its first page. Akin's service-level catalogue test returned 2 Remote OK results alongside 8 Jobicy results for a remote-work query. The initial activation is complete; the remaining validation boundary is the live EventLink HTTP route and browser/Flutter screen, which were not exercised in that smoke test.

## Provider evidence and conditions

- Official API: https://remoteok.com/api
- Official FAQ: https://remoteok.com/faq
- Official robots/content signals: https://remoteok.com/robots.txt
- Public feed is free and requires no API key.
- The API response itself begins with a legal notice requiring a followed backlink to each Remote OK listing and explicit attribution to Remote OK. It prohibits use of the Remote OK logo without written permission.
- robots.txt declares search=yes, ai-train=no, and use=reference; it also requests a one-second crawl delay. The connector therefore never trains or fine-tunes models on this data, never downloads logos, and retains only structured listing metadata. It does not retain or forward full descriptions to a generative model.
- The FAQ expressly allows public job aggregators to share the feed under attribution and per-job original links.
- The API returns the latest approximately 100 records. It does not provide stable pagination or a status endpoint. Absence from a later feed response is not proof that an offer is closed.
- API salary fields have no currency or period field. Do not infer USD/year or any other unit from the numeric values.

## Connector

- Connector ID: remote-ok-public-jobs-api-v1
- Configuration: SOURCE_CONNECTOR_REMOTE_OK
- Access method: OFFICIAL_API
- MIME: application/json
- Fixed endpoint: https://remoteok.com/api
- Hard maximum: 100 records per discovery.
- No authentication or secret key.
- Response size is capped at 8 MiB; redirects are disabled; public-network DNS pinning is used.
- The API's leading legal notice is validated on every response. Missing/changed attribution terms cause fail-closed behavior.
- Retained fields: provider ID, title, company, location, tags, publication date, optional numeric salary range, original/verified flags, original Remote OK listing URL, and attribution.
- Excluded fields: full HTML descriptions, company logos, other image/media URLs, and apply URLs other than the canonical Remote OK listing URL.
- Search filtering is deterministic across title, employer, location and tags.
- The connector does not infer Benin eligibility, salary currency/period, application deadline, or closure from feed disappearance.

## Governance scope and pre-activation gate (historical)

Before activation, Remote OK had to be registered through POST /api/v1/admin/sources and only the following exact tuples could be approved for opportunity_discovery. This gate was satisfied in the Activation record below:

- OFFICIAL_API / DISCOVER / application/json
- OFFICIAL_API / STORE_CONTENT / application/json
- OFFICIAL_API / REDISTRIBUTE_CONTENT / application/json

Approved host: remoteok.com.

Policy references:
- https://remoteok.com/faq
- https://remoteok.com/robots.txt
- https://remoteok.com/api (API-provided terms notice)

The pre-activation control required SOURCE_CONNECTOR_REMOTE_OK to remain unset until a real source ID and the exact authorization existed. The private runtime binding is now configured with the registered source ID; no example UUID is used.

## Operational policy

- Refresh no more frequently than hourly and respect the one-second crawl delay.
- Always show “Remote OK” as the source and a normal followed link to the original listing.
- Never use Remote OK logo assets without written permission.
- Do not train or fine-tune models on Remote OK content.
- A missing listing in the latest-100 feed is not a closed listing. Do not automatically mark records closed based only on absence.
- Recheck the live API notice on each fetch. If attribution terms change or disappear, the connector fails closed.

## Initial implementation snapshot — before activation

- Official API response was checked live on 31 December 2026: the response contained the terms notice plus 100 job records.
- Connector implementation and offline contract tests are present.
- The catalog API classifies the retained structured metadata with the existing deterministic OpportunityRelevancePolicy; no source assertion extractor or generative description summary is enabled for Remote OK.
- At the time of this initial implementation snapshot, source governance registration, runtime binding, ingestion and catalog publication were pending. Those steps were completed in the Activation record below.

## Pre-activation implementation verification snapshot — 31 December 2026

- Live connector smoke test: 10 current records retrieved from the official API; every retained item had a canonical Remote OK URL and source label. No description text was retained.
- Offline Remote OK connector contract tests: 5 passed.
- Opportunity Agent complete unit suite: 1,720 passed.
- Opportunity Agent Ruff check: all checks passed.
- EventLink Akin service tests at this pre-activation snapshot: 109 passed; the later activation validation expanded this to 112 passed (see Activation record).
- Docker Compose configuration validation: passed.
- API, worker and scheduler images: built successfully; the built API image successfully imported the Remote OK connector.
- Historical state at this snapshot only: containers had not yet been recreated, the runtime binding was unset, governance registration was pending, and ingestion had not started. These items were subsequently completed as recorded below.
- No commit, push or merge was performed.


## Activation record — 31 December 2026

- Registered source ID: 01a2cb9c-b716-7740-ba2d-6159823e27f1.
- Governance: APPROVED, revision 2.
- Approved exact scope: OFFICIAL_API / DISCOVER / application/json / opportunity_discovery; OFFICIAL_API / STORE_CONTENT / application/json / opportunity_discovery; OFFICIAL_API / REDISTRIBUTE_CONTENT / application/json / opportunity_discovery.
- Approved host: remoteok.com.
- No ANALYZE_CONTENT operation was approved. The Remote OK pipeline therefore does not run a source assertion extractor or generative summary; it retains the bounded structured metadata and applies the existing deterministic catalogue presentation/classification rules.
- Private runtime binding was added to the Opportunity Agent .env with mode 0600; Remote OK discovery is scheduled hourly, with a 61-minute initial delay after health checks.
- API, worker and scheduler were recreated from the built local image. PostgreSQL was not recreated; schema head 0033_jobicy_listing_status_tracking was already current, and Remote OK required no migration.
- Health check completed successfully. PostgreSQL operational status is ENABLED (version 1), observed by remote-ok-public-jobs-api-v1.
- First discovery job 566dafab-9ed2-4141-8d1b-9510e51aa48b completed with status succeeded: 25 discovered and 25 persisted.
- Authenticated catalog read returned HTTP 200 and included 25 Remote OK records on the first 50-item page, classified as JOB, each with the required attribution and original listing link.
- The Akin execution service was exercised against the live catalog using the deterministic planner and without Web/X discovery for isolation: 10 results, comprising 2 Remote OK and 8 Jobicy records. Remote OK cards carried employer, location, tags, provider attribution and original URL. Benin eligibility remained NOT_STATED; missing salary currency/period and missing application deadline were not inferred.
- Akin's remote-work ranking now recognizes distance / télétravail / remote as synonyms for the governed remote_jobs collections and reserves result slots for both Remote OK and Jobicy when both have matches.
- EventLink targeted tests: 112 passed; Flutter Akin model tests: 12 passed. Opportunity Agent full unit suite: 1,720 passed; Ruff checks on Opportunity Agent: all checks passed.
- The EventLink backend HTTP process was not running during the Akin smoke test, so the service execution was tested directly against the live catalogue rather than through POST /agent/messages. The Flutter model parsing was tested; no browser UI session was used.
- No commit, push or merge was performed.

## EventLink HTTP-route and Flutter widget verification — 31 December 2026

- EventLink's local FastAPI backend was launched with a temporary, isolated MongoDB database and a temporary access token; the existing user database and saved conversations were not used.
- Real authenticated `POST /agent/messages` returned HTTP 200 in approximately 3.04 seconds. The live Gemini planner ran (`planning_mode=gemini`), the catalogue returned 939 source items, and the response contained 10 results: 8 Jobicy and 2 Remote OK.
- Both Remote OK results carried original publication URLs. The API response retained `benin_specific_eligibility=NOT_STATED` and no invented application deadline.
- Authenticated `GET /agent/conversations/{conversation_id}` returned HTTP 200. The isolated history contained the user and assistant messages, one execution, and all 10 catalogue results, including both Remote OK results.
- The isolated MongoDB test database, temporary JWT, environment and response files were removed after verification.
- Flutter's maintained widget/service/model/card test suites passed: 24 tests across `akin_agent_screen_test.dart`, `agent_service_test.dart`, `agent_model_test.dart` and `akin_opportunity_card_test.dart`.
- A widget-test attempt using the live HTTP server was not a valid browser/device E2E run: Flutter's test binding substituted its HTTP client and the audio plugin had no native test channel. Therefore the actual browser/device screen session is still not claimed as verified; the real HTTP endpoint/persistence and the UI widget behavior were verified separately.
- No source code changes, commit, push or merge were made during this verification step.
