# LeBoursier public catalogue connector

Date: 31 December 2026

## Technical implementation

A fixed-endpoint, metadata-only connector has been implemented for `https://leboursier.net/bourses/`:

- Connector ID: `leboursier-catalogue-web-v1`.
- Adapter reads the public catalogue page, caps response size at 5 MiB, refuses redirects and non-HTML responses, and bounds the parsed entry count.
- It extracts card title, catalogue ID, explicitly displayed date window, country/level/discipline metadata and the link labelled `Site officiel`.
- Every record links back to its LeBoursier card; the official destination is stored separately and is never presumed to be an application link.
- Expired entries are filtered using the catalogue's explicit timestamp. Missing deadlines, organizer, eligibility, amount, currency and application URL remain unknown.
- Full descriptions, editorial guides, images, logos and full page text are not retained. Attribution and limitations accompany each source item.
- Connector is wired into the operator allowlist settings and registry selection, including API, worker and scheduler Compose environment bindings.
- Deterministic metadata extractor emits evidence-backed assertions for title, catalogue ID and an explicitly listed deadline only.

## Verification

- Ruff check: passed for connector, extractor, settings and focused tests.
- Focused automated tests: 20 passed (connector parser/extractor and source settings).
- Live upstream health check: succeeded; HTML response 854,103 bytes.
- Live discovery: succeeded; 25 records returned from 181 parsed catalogue entries. Sample records included Nanyang President's Graduate Scholarship, Erasmus Mundus EMLE, PlantHealth, Chinese Government scholarships and WTO internships. These are catalogue discoveries, not verified currently-open opportunities.

## Governance and runtime activation gate

The connector is technically implemented and its live upstream fetch is verified. It is **not yet configured in the production Opportunity Agent**, and no live catalogue records have been persisted there. `SOURCE_CONNECTOR_LEBOURSIER_CATALOG` remains `null` until a genuine source-governance record is registered and owner-approved through the authenticated `/api/v1/admin/sources` workflow. Registration and approval require the project owner's ZITADEL bearer token; no token is present in the remote execution context, and this integration does not bypass governance by inserting records directly into PostgreSQL.

Suggested narrow approval scope for owner review: public catalogue metadata discovery and storage for opportunity discovery, with attribution and source links; no full text, images, logos, content analysis of descriptions, or training. Confirm LeBoursier's applicable terms before granting any broader rights. After approval, bind the returned source ID, rebuild/restart API, worker and scheduler, run the scheduled discovery, and verify catalogue and Akin visibility.
