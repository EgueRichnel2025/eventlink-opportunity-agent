# Opportunities for Africans — public RSS metadata connector

Date: 31 December 2026

## Access and source review

- Main site: https://www.opportunitiesforafricans.com/
- Public RSS feed: https://www.opportunitiesforafricans.com/feed/
- Public WordPress REST API root responds successfully; the RSS feed is preferred for the least intrusive integration.
- `robots.txt` was fetched on 31 December 2026; its wildcard `Disallow` directive is empty and it advertises a sitemap index. The sitemap endpoints returned HTTP 500 during this check.
- The site's Privacy Policy says OFA shares opportunities to disseminate information to the public and recommends checking the opportunity provider's own site. It also describes privacy handling; it is not an explicit content-reuse licence.
- The site's Disclaimer warns about impersonation/scams and disclaims responsibility for third-party opportunity accuracy.
- A Submit an Opportunity page and Contact Us page exist. No dedicated Terms of Use or explicit syndication/republication licence was located during this review.

## Bounded connector design

Connector ID: `opportunities-for-africans-rss-v1`.

- Reads the public RSS feed in WordPress `paged` batches (10 entries per page observed).
- Extracts only title, GUID/post ID, same-domain article permalink, publication date, first WordPress category and attribution metadata.
- Discards RSS descriptions/excerpts. No full article pages, body text, images, logos, applicant eligibility, funding amounts or application links are stored.
- RSS publication time is not treated as an application deadline. OFA is a secondary publisher; official-organizer verification remains required.
- Article links are restricted to the OFA HTTPS hostname allowlist. Requests use the existing bounded public-network transport; no redirects or environment proxy overrides are enabled.

## Governance gate

The site exposes a public feed and does not block general crawlers in its current `robots.txt`. This supports bounded feed access, but it does not by itself grant a redistribution licence. The initial owner review should approve only PUBLIC_FEED health, discovery, structured metadata analysis and storage. `REDISTRIBUTE_CONTENT` must remain unapproved until the owner confirms the precise metadata display/reuse basis or OFA grants written permission.

Attribution required for any later approved display: `Source : Opportunities for Africans. Cette fiche est une piste de découverte ; vérifiez les conditions et la candidature auprès de l'organisateur officiel.`
