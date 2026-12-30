# European Commission Funding & Tenders — activation record

**Activation date:** 2026-12-27
**Source ID:** `01a2b801-67ad-7476-8a49-deb5da6da4ac`
**Governance:** `APPROVED`, revision 2
**Operational state:** `ENABLED`, observation version 2

## Owner decision

The project owner registered the source through `POST /api/v1/admin/sources` and approved it through `POST /api/v1/admin/sources/{source_id}/approve`.

The approved scope is deliberately limited to:

- `OFFICIAL_API / DISCOVER / application/json / opportunity_discovery`
- `OFFICIAL_API / STORE_CONTENT / application/json / opportunity_discovery`
- `OFFICIAL_API / ANALYZE_CONTENT / application/json / opportunity_discovery`

Approved hosts are empty. This decision does not authorize official-page fetching, redistribution/display, or any separate third-party content reuse. The review due date is 2027-03-27.

## Runtime activation

- Added the source binding to the local ignored `.env`: `SOURCE_CONNECTOR_EU_FUNDING_TENDERS` references the approved source ID, with `max_results_per_discovery=25` and `request_timeout_seconds=15`.
- `docker compose config --quiet` passed.
- Rebuilt `eventlink-opportunity-agent:local` and recreated only `api`, `worker`, and `scheduler`. PostgreSQL, RabbitMQ, and the migration service were not recreated or migrated.
- The worker loaded the EU connector and the Grants.gov connector; the scheduler registered health and discovery jobs for both.
- The European Commission Search API health request returned HTTP 200. The database recorded `ENABLED` for `eu-funding-tenders-api-v1`.

## First discovery result

The first EU discovery page returned 25 items and completed the existing worker pipeline:

- 25 source items and 25 source-item versions persisted.
- 425 source-field assessments: 250 `explicit`, 175 `missing`, 0 `conflicting`.
- 250 extracted assertions with 250 linked evidence records.
- 25 canonical opportunity records linked to the EU source items; all remain `CANDIDATE`.
- No eligibility, student eligibility, amount, or funding assertions were generated.
- The discovery cursor advanced only after assertion extraction and match-candidate retrieval completed.

The first page includes general EU programme topics; ingestion is not a Benin/student eligibility decision. These candidates must remain unverified until a separate official-page review supplies explicit eligibility and funding evidence.

## Remaining publication boundary

This activation enables source discovery, storage, deterministic analysis, and internal candidate projection. It does **not** expose the EU records to EventLink users.

The current read-only `GET /api/v1/opportunities` catalog is installed against `SourceConnectorSettings.grants_gov` only (`bootstrap/opportunity_catalog.py`). Its `ListSourceItems` use case separately requires `REDISTRIBUTE_CONTENT / application/json / opportunity_discovery`; that operation was not part of this EU approval. The catalog endpoint also requires its configured service Bearer token. Do not add redistribution permission implicitly or present EU candidates as published opportunities. A separate owner decision and a multi-source catalog integration are required before user-facing display.

The separate official-page verifier also remains inactive for this source: `ec.europa.eu` is not in an approved-host allowlist, and no `PUBLIC_WEB_PAGE` permissions were granted. No EU topic page was fetched in this activation.

## Operational safeguards

The connector continues to use a fixed official HTTPS API endpoint, grant/cascade-funding type filters, non-closed status filters, one result language per query, bounded pagination, and deterministic field extraction. Missing applicant eligibility, student eligibility, funding amounts, co-funding, and application URLs remain missing unless established by an approved separate review. Third-party rights are not presumed.
