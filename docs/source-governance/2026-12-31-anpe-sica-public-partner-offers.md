# ANPE SIC@ — public partner job-offer relay

## Decision and evidence

ANPE SIC@ is the first Benin-based employment source integrated through the
Opportunity Agent connector architecture.

The current SIC@ legal notice is dated 15 November 2026. It identifies the
National Employment Agency of Benin (ANPE) as the platform publisher and states
that reproduction of platform content is prohibited without prior permission,
except for personal use or relaying a job offer while citing its source. The
same notice distinguishes ANPE-managed offers, which it says are verified by
ANPE services, from partner offers, which remain the responsibility of their
authors.

Official evidence:

- Legal notice: https://sica.anpe.bj/mentions-legales
- Public partner offers: https://sica.anpe.bj/portail-offres-externe
- Public offer directory: https://sica.anpe.bj/portail-offres
- Public robots policy: https://sica.anpe.bj/robots.txt

The portal's first-party web application currently calls the following JSON
endpoints without a user account:

- GET https://sica-api.anpe.bj/api/offresExternes/published?page={page}&size={size}
- GET https://sica-api.anpe.bj/api/offresExternes/pushised/one/{numeric_offer_id}

These are observed application endpoints, not a published third-party developer
API contract. Treat them as changeable implementation details. Do not describe
them to providers or users as a supported public integration API. The connector
is limited to these exact fixed paths and the official ANPE API host.

The public robots.txt currently has no disallow rules. This is a technical
crawl signal only; it does not itself grant content rights. The basis for
relaying these job offers is the specific attribution exception in the legal
notice above.

## Connector behavior

Connector ID: anpe-sica-partner-offers-api-v1

Configuration: SOURCE_CONNECTOR_ANPE_SICA

The connector reads only the offresExternes partner-offer collection. It
requests at most five offers per discovery by default, with a hard maximum of
ten. It fetches each selected offer's detail JSON through the same fixed
first-party API host and retains only an allowlisted set of factual metadata
plus a visible description excerpt capped at 1,200 characters.

The connector deliberately:

- preserves PUBLIE, deadline, closing, publication-window and effective-date
  fields separately; it never infers that applications are open from PUBLIE;
- keeps dates as published and stores calendar dates without assuming a timezone
  for timezone-naive provider timestamps;
- marks the publisher responsibility as partner_author, because SIC@ states
  that partner offers are the responsibility of their authors;
- attributes every item to ANPE SIC@ and links back to the official SIC@ offer
  detail route;
- omits dedicated email and phone fields, masks visible email addresses and
  labelled phone numbers inside short excerpts, and ignores account/candidate
  information, partner attachment URLs and personal names of platform operators;
- never downloads PDFs, images or other attachments and never follows redirects;
- caps each JSON response at 2 MiB and uses the existing public-network
  DNS-pinning transport;
- records when detail data is unavailable and falls back to the public listing
  metadata rather than inventing missing fields.

This connector is exclusively for job-offer relaying. It does not authorize
general crawling of SIC@, candidate-account access, employer-account access,
candidature submission, CV collection, or reuse of partner logos and media.

## Required internal governance

A source registration and current approved authorization are still required
inside EventLink's source-governance registry. The terms' narrow relay exception
is the basis for this use; the application must still fail closed until the
operator records the source and approved scope.

Exact usage tuple:

- access method: OFFICIAL_API
- content type: application/json
- purpose: opportunity_discovery
- operations required: DISCOVER, FETCH_DETAILS, STORE_CONTENT,
  REDISTRIBUTE_CONTENT

Do not approve TRANSFER_MEDIA. No media or attached documents are fetched.
Do not reuse a search-provider, RSS, or official-page grant for this connector.

The live connector binding must remain unset until the ANPE SIC@ source record
exists and the internal governance revision has the required operations. Then
set SOURCE_CONNECTOR_ANPE_SICA to JSON containing that registered source_id,
max_results_per_discovery (1–10, default 5), and
request_timeout_seconds (greater than 0 and at most 30, default 12).

Example only:

    SOURCE_CONNECTOR_ANPE_SICA='{"source_id":"<registered-source-uuid>","max_results_per_discovery":5,"request_timeout_seconds":12}'

## Verification status

- Public listing and detail endpoints were manually checked on 31 December 2026.
- The public partner listing returned paginated JSON; the detail endpoint returned
  a matching offer record when addressed by its numeric ID.
- The connector and its HTTP contract are covered by offline tests.
- No source registry record or authorization grant is created by this code change.
- No production connector binding is activated by this code change.
- The connector does not independently validate the claims made by partner
  employers; users must consult the original offer and verify details with its
  author before applying.
