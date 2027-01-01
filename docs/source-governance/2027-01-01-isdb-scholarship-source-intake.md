# IsDB — intake for the 2027–2028 scholarship source

**Review date:** 1 January 2027
**Candidate:** Islamic Development Bank (IsDB) — Scholarship Programs
**Current decision:** **HOLD — written permission / compatible partner access required before automated collection, persistent storage, AI processing, or EventLink publication**
**Registry:** no IsDB record found in the active source-authorization registry
**Connector / binding:** none
**Operational state:** not configured; no discovery job has been run
**Permission request:** sent on 1 January 2027 to WebsiteFeedback@isdb.org; Gmail message ID: 1a2ceb77688952de. Awaiting written response.

## 1. Source value and verified call

The official IsDB scholarship portal announces the 2027–2028 cycle. The member-country call currently communicated to Benin covers:

1. Master of Science (M.Sc.) scholarships for IsDB Least Developed Member Countries;
2. Merit scholarships for Ph.D. and post-doctoral research in high technology;
3. The IsDB Concessional Fund programme for undergraduate studies and technical/vocational training.

The IsDB announcement reproduced in the official Beninese ministry notice gives **8 January 2027** as the application deadline and directs candidates to the IsDB scholarship portal. The Beninese notice explicitly includes nationals of IsDB member countries, including Benin.

The IsDB M.Sc. booklet lists Benin among its eligible Least Developed Member Countries. The IsDB ICF undergraduate booklet also lists Benin among its eligible LDMC countries. This does not mean that every Beninese applicant qualifies: each programme has its own academic, age, field, admission, financial-need and other criteria. The SPMC programme for Muslim communities in non-member countries must not be presented as the relevant Benin route.

Official references:
- IsDB Scholarship Programs 2027–2028: https://www.isdb.org/scholarships
- Programme overview: https://www.isdb.org/scholarships/scholarship-programs
- Official FAQ: https://www.isdb.org/scholarships/frequently-asked-questions-faqs-0
- IsDB terms and conditions: https://www.isdb.org/terms-conditions
- Beninese official notice: https://bourses.enseignementsuperieur.gouv.bj/banque-islamique-de-developpement-bid-appel-a-candidatures-pour-les-bourses-detudes-2027-2028/
- IsDB M.Sc. booklet (official IsDB-hosted PDF): https://beta.isdb.org/sites/default/files/media/documents/2026-10/Booklet%20-%20MSC_Master.pdf
- IsDB ICF undergraduate booklet (official IsDB-hosted PDF): https://beta.isdb.org/sites/default/files/media/documents/2026-11/Booklet-%20ICF%20UNDERGRADUTE%20FOR%20LDMCs_0.pdf

## 2. Terms and permitted use

The IsDB Terms & Conditions currently published on its official website state:

- Clause 1 limits downloading and copying website materials to personal, non-commercial use and says there is no right to resell, redistribute or create derivative works.
- Clause 10 permits reproduction/translation of a limited extract without written permission when IsDB is cited, defining the limit as no more than 400 words or two tables/graphs and no more than 10% of the relevant material.
- Clause 11 directs requests for permission to reproduce/translate more than a limited extract or to modify IsDB materials to WebsiteFeedback@isdb.org.
- Clause 14 reserves IsDB names, logos and other marks except where expressly permitted or licensed.

The limited-extract clause is not treated as an affirmative licence for EventLink's automated or systematic acquisition, database creation, AI processing, translation/summarisation, derived metadata, or ongoing public/commercial display. The terms do not document a public read API, partner feed, data licence, or permission for those product uses. A public webpage or application portal is not proof of an integration right.

**No scraping, reverse-engineering of the SmartSimple application portal, bulk download, scheduled polling, or persistent ingestion is enabled.** Do not copy the IsDB logo, programme-booklet layouts, photos or substantial text into EventLink or generated promotional assets.

## 3. Permission required before technical activation

Request written confirmation from IsDB for the precise EventLink use case, including:

1. an officially supported read method (API, RSS/feed, partner export, or an expressly authorised page-access method), hosts, rate limits and refresh frequency;
2. permission for automated retrieval of the scholarship announcement and programme metadata;
3. permission to retain the minimum factual fields needed for opportunity discovery: programme title/type, study level, eligible countries, disciplines, explicit eligibility criteria, deadline, benefits/obligations, official programme URL and application URL;
4. permission for automated/AI-assisted extraction, classification, translation and concise original-language summaries based on those facts;
5. permission to display those summaries and limited factual metadata in EventLink/Akin, with IsDB attribution and direct links, including clarification of whether this is allowed in a public and potentially commercial product;
6. correction, takedown, retention and deletion requirements;
7. confirmation of whether IsDB wordmarks, logos, photographs and booklet artwork are excluded unless separately licensed.

WebsiteFeedback@isdb.org is the permission contact named in clause 11. scholar@isdb.org is the Scholarship Team contact named by the current programme FAQ. The permission request was sent on 1 January 2027 to WebsiteFeedback@isdb.org (Gmail message ID 1a2ceb77688952de). No external form was submitted.

## 4. Proposed safe EventLink representation after written approval

If permission is obtained, use a dedicated IsDB connector only for the exact approved method and fields. Each opportunity must be separate by programme route rather than represented as one broad generic scholarship.

Keep the following distinctions explicit:
- M.Sc. route: master's level; apply the M.Sc. booklet's country list and programme-specific requirements.
- Merit route: Ph.D. / post-doctoral research in high technology; do not infer that all research areas qualify.
- ICF route: bachelor / technical diploma; identify it accurately as a concessional, interest-free loan repaid under the programme's local arrangements, not automatically a grant or fully funded scholarship.
- SPMC route: non-member-country Muslim communities; do not include it as a Benin-eligible route without a separate current authoritative basis.

Only publish fields explicitly supported by the applicable programme booklet/call. Never infer an award amount, application window, full-funding status, eligibility, or admission guarantee.

## 5. Current technical findings and next gate

- Repository search found no IsDB connector, metadata extractor, configuration binding, or IsDB-specific tests.
- A read-only query of the active source_authorizations registry returned no IsDB source record.
- There is no IsDB source ID, no approved scope, no operational-state row, and no worker/scheduler binding.
- No database rows, source items, assertions, or canonical opportunities have been created for IsDB.
- The current EventLink/Opportunity Agent working tree contains many pre-existing uncommitted changes. They have been left untouched; this intake note is the only new file added by this IsDB review.

After receiving permission:
1. preserve the permission evidence and version the exact approved use scopes;
2. register IsDB through the owner-authenticated governance API in REVIEW_REQUIRED;
3. approve only the exact supported access method, operations, content type, host and purpose documented by the permission;
4. implement a dedicated connector and deterministic field extractor;
5. test against an approved set of current programme notices, including idempotency, date/eligibility ambiguity, country lists and attribution;
6. configure API, worker and scheduler; verify live health, discovery, persistence, assertions and canonical projection;
7. test Akin search and the Flutter provider/attribution/link rendering;
8. only then mark the provider operational.

## 6. Permission request sent

**To:** WebsiteFeedback@isdb.org
**Subject sent:** Request for permission and supported data access — IsDB Scholarship Programmes in EventLink

Dear IsDB Communications and Scholarship Teams,

We are preparing EventLink, an opportunity-discovery platform that helps students and early-career applicants find scholarships and other programmes and directs them to the official application channel.

We would like to request written permission and technical guidance before integrating the IsDB Scholarship Programmes into EventLink/Akin.

Could IsDB confirm whether it can authorise EventLink to:
- retrieve scholarship announcement metadata automatically through an official API, feed, partner export, or another method expressly approved by IsDB;
- extract and retain limited factual fields such as programme name, level, eligible countries, disciplines, application deadline, benefits and obligations, and official application links;
- use automated tools, including AI-assisted classification and translation, to produce concise original summaries of those facts;
- display those summaries with clear IsDB attribution and direct links to the original IsDB programme and application pages in a public-facing product?

We would comply with any approved host restrictions, quotas, refresh limits, attribution wording, correction/takedown requirements and retention period. We do not request permission to reproduce full booklets, substantial passages, photographs, programme artwork, or IsDB logos; those would remain excluded unless separately licensed.

Please also let us know whether the current terms permit this use, whether a separate data/content licence is required, and which IsDB office or authorised representative can approve it in writing.

Thank you for your guidance.

Kind regards,
EventLink Team
