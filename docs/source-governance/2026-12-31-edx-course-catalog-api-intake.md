# edX Course Catalog API — EventLink intake

**Date:** 2026-12-31
**Provider:** edX
**Integration method:** edX Course Catalog API (OAuth 2.0, JSON)
**Implementation status:** Connector implemented locally; activation pending edX API approval, catalog provisioning, EventLink source registration, and governance approval.

## Approved technical route

Use only the documented API host `https://api.edx.org` and its OAuth token endpoint:

- `POST /oauth2/v1/access_token`
- `GET /catalog/v1/catalogs/{catalog_id}/`
- `GET /catalog/v1/catalogs/{catalog_id}/courses/?limit={n}&offset={n}`

The Course Catalog API guide says the client must request API access, receive credentials, and use the catalogs that edX has created for it. The API is informational and is not to be used for affiliate marketing. Affiliate tracking must be handled separately through edX's official affiliate program.

## Scope of the connector

The EventLink connector:

- uses a configured OAuth client ID and secret;
- binds to one edX-created catalog ID;
- requests one bounded page of active courses at a time;
- uses API JSON only; it does not scrape edX web pages;
- stores course title, course key, organization names, subjects, level, structured course run dates, language, pacing, effort, seat types, price, currency, and upgrade deadline when present;
- preserves the official edX course URL and visible source attribution;
- excludes course descriptions, images, videos, staff biographies, learner account data, and course materials;
- does not infer country eligibility or payment availability from absent data.

The application must keep the connector disabled until edX approves the API client and provisions the catalog. An approved connector does not, by itself, grant EventLink permission to redistribute course materials or to use edX's affiliate program.

## Access request requirements

The published API guide requests:

1. A dedicated edX account with a public username matching the organization's identity.
2. An API Access Request submitted at `https://courses.edx.org/api-admin`.
3. Organization name, website, mailing address, and application description.
4. edX review and approval before generating client credentials.

The user must submit the form and accept the API terms as an authorized representative. EventLink must not invent a company name, address, website, or accept terms on the user's behalf.

## Activation checklist

- [ ] Richnel / EventLink organization account established with an accurate organization identity.
- [ ] edX API Access Request submitted by an authorized representative.
- [ ] edX written approval received.
- [ ] edX-created catalog ID received and its intended coverage confirmed.
- [ ] OAuth client ID and secret stored in the deployment secret manager.
- [ ] EventLink source registered through the authenticated owner/admin governance API.
- [ ] Exact `OFFICIAL_API + application/json` scope approved for course discovery, metadata storage, and required Akin display.
- [ ] Connector source UUID and catalog ID configured in `SOURCE_CONNECTOR_EDX_COURSE_CATALOG`.
- [ ] API health, pagination, metadata mapping, attribution, and Akin rendering verified in a real environment.
- [ ] User-triggered search tested end to end.

## Governance caution

The edX Terms of Service updated 2026-12-10 prohibit accessing or searching the edX Service using external engines, software, tools, agents, spiders, robots, crawlers, or data-mining tools other than edX-provided software/search agents. EventLink therefore does not implement web scraping. The API path is used only after edX has granted API access and issued credentials. The exact permitted scope must be reviewed before any source is approved for EventLink display.

## References

- edX Terms of Service: https://www.edx.org/edx-terms-service
- edX Course Catalog API guide: https://course-catalog-api-guide.readthedocs.io/en/latest/intro_edx_apis.html
- Authentication and API approval process: https://course-catalog-api-guide.readthedocs.io/en/latest/authentication/index.html
- Course Catalog API reference: https://course-catalog-api-guide.readthedocs.io/en/latest/course_catalog/catalog.html
- Official edX affiliate program (separate from the Course Catalog API): https://www.edx.org/affiliate-program

## EventLink integration status (local implementation)

The following local code paths are now implemented:

- Connector: `edx-course-catalog-api-v1`, bound to exactly one edX-provisioned catalog and OAuth client.
- Configuration: `SOURCE_CONNECTOR_EDX_COURSE_CATALOG` (JSON secret configuration; commented template only in `.env.example`).
- Metadata extractor: explicit assertions for title, provider organization, published course level, and official course URL only.
- Projection: edX entries are classified as `LEARNING_RESOURCE`, not as scholarships, grants, jobs, or funded opportunities.
- On-demand API: `POST /api/v1/opportunities/edx/discover`, bounded to at most five catalog pages per user search and protected by the internal Opportunity Catalog service token.
- Akin: calls the endpoint only when the user's request is classified as a training search and `OPPORTUNITY_AGENT_EDX_DISCOVERY_ENABLED=true`.
- Flutter: renders language, level, session dates, enrollment period, pacing/effort, audit access, and paid/verified seat distinctions.
- No scheduler or periodic monitoring was added.

The catalog API route is subject to separate source-governance decisions for:
- `OFFICIAL_API / DISCOVER / application/json / course_catalog_discovery`
- `OFFICIAL_API / STORE_CONTENT / application/json / course_catalog_discovery`
- `OFFICIAL_API / REDISTRIBUTE_CONTENT / application/json / opportunity_discovery`

The exact source UUID must first be registered and approved through the existing owner/admin governance flow. The API route intentionally fails closed when the OAuth client or catalog is absent, when discovery/storage is not approved, or when redistribution/display is not approved.

## Current verification

Focused automated tests for the local Opportunity Agent integration passed on 2026-12-31:
- edX connector and OAuth contract
- compact metadata extraction and provenance assertions
- settings and duplicate-source-ID validation
- learning-resource classification and opportunity projection
- on-demand catalog API route, internal service authentication and governance denial

Flutter model tests also cover parsing of course metadata and distinguish an explicitly zero-priced audit seat from a paid/verified certificate.

These tests use mocked API responses. They do **not** prove live access to edX. Real integration testing remains blocked until edX approves the API client, provisions a catalog, and issues the OAuth credentials. The EventLink Akin flag intentionally remains false until the source is configured and governed.
