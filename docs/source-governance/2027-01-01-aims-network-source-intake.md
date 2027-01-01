# AIMS Network — source intake for 2027 postgraduate programmes

**Review date:** 1 January 2027
**Initial scope:** AIMS Cameroon, with later centre-by-centre expansion across the AIMS Network
**Decision:** **HOLD — written permission required before automated monitoring, copying, storage, AI processing, or public display in EventLink/Akin**
**Registry:** no AIMS source record found in the active source-authorization registry
**Connector / binding:** none
**Operational state:** not configured; no discovery job has been run
**Applicant personal data:** explicitly out of scope

## 1. Opportunity value and programme coverage

The AIMS Network comprises centres in Cameroon, Ghana, Rwanda, Senegal and South Africa, plus the Research and Innovation Centre in Rwanda. The official central portal and network FAQ describe a shared admissions portal with centre-specific programme differences.

The current 2027 intake page and central FAQ indicate a closing date of **31 March 2027** for the network's principal Master's applications. Applications are submitted through the AIMS Network admissions portal. The candidate must apply to one centre/programme in the main Structured or Co-operative Master's stream; optional referrals to other centres are separately controlled.

AIMS Cameroon currently lists:
- Structured Master's in Mathematical Sciences, with streams including Climate Science, Data Science, Fundamental Science and Security in Information and Communication Technologies;
- Co-operative Master's, including Data Science and Mathematical Epidemiology.

The central FAQ says applicants from all African countries may apply. Typical admission requirements are a four-year university degree or French-system Master 1 in mathematics, science or engineering with a substantial mathematics component, and age 27 or below subject to specified exceptions. The Cameroon centre FAQ states a three-year bachelor's degree is not sufficient for its main programme; exceptions differ by centre and programme.

Funding must be represented per programme and centre:
- All applicants accepted into the Structured Master's receive a full scholarship according to the AIMS Network FAQ.
- For the Co-operative Master's, full scholarships are currently awarded to exceptional admitted students at Cameroon, Ghana and Senegal; this must not be represented as guaranteed for all applicants.
- The central portal says the scholarship generally covers tuition, accommodation, meals, health insurance, learning materials and a living stipend; individual call terms govern the actual package.
- The separate AIMS South Africa AI for Science Master's 2027–2028 has its own application process and round-specific deadline (8 March 2027 for the first online-selection round, as stated on its official page). Do not conflate it with the 31 March central deadline.

The official central FAQ further indicates that the structured programme is normally 10 months and the Co-operative Master's 18 months. Every centre-specific call must be modelled separately rather than inferred from network-level summaries.

## 2. Official references reviewed

- AIMS Network: https://aims-network.org/
- AIMS Network — Terms and Conditions: https://aims-network.org/terms-and-conditions/
- AIMS Network — official applicant FAQ: https://apply.aims-network.org/faq
- AIMS Network — programme overview: https://apply.aims-network.org/masters-programmes
- AIMS applicant privacy notice (version 1.0, 15 December 2026): https://apply.aims-network.org/privacy-notice
- AIMS Cameroon — 2027–2028 application page: https://aims-cameroon.org/application/
- AIMS Cameroon — French FAQ: https://aims-cameroon.org/fr/study/faqs/
- AIMS Cameroon — contact: https://aims-cameroon.org/contact-us/
- AIMS South Africa — AI for Science: https://ai.aims.ac.za/apply

## 3. Terms and access restrictions

The AIMS Network Terms and Conditions define the site broadly to include aims-network.org and other features, applications, emails, content, downloads and services.

The Terms state that:
- intellectual-property rights in site content are owned by AIMS or its licensors;
- the granted licence is only temporary, personal, non-commercial and transitory viewing;
- users may not modify or copy materials, use materials for commercial purpose or public display (commercial or non-commercial), or transfer/mirror them to another server;
- users may not use robots, spiders, other automated devices or manual processes to monitor or copy web pages or site content, or network-monitoring software to extract usage data;
- ungranted rights are reserved.

These are direct restrictions on the proposed automated source integration. A public application portal, search-engine visibility, or the fact that public programme details can be read by a person does not provide EventLink with permission to automate monitoring, create a persistent catalogue, use AI to process the material, or display derived summaries in a public product.

The applicant privacy notice governs personal information submitted by applicants and referees. EventLink must not access or ingest applicant profiles, application records, transcripts, CVs, reference details, assessment records, disability/refugee/gender disclosures, credentials, or application-status data. The proposed source integration is limited to public programme announcements and their factual metadata, subject to separate written permission.

**No crawler, scraper, polling job, RSS/API integration, browser automation, portal account, or persistent storage is enabled.** Do not reverse-engineer the portal or use another search provider to circumvent AIMS' restrictions.

## 4. Permission required before implementation

AIMS Cameroon publishes info@aims-cameroon.org for programme and partnership questions. The terms direct questions to any AIMS centre.

Request written confirmation for the precise EventLink/Akin use case:
1. whether AIMS has an official API, RSS/Atom feed, partner export, or other supported data-sharing interface;
2. whether AIMS authorises automated retrieval from the exact approved hosts, and at what rate, frequency and technical limits;
3. whether EventLink may retain a restricted set of programme-level factual fields (centre, programme title, level, stream, cohort/intake, eligibility, country coverage, deadlines, funding coverage and conditions, duration, delivery mode, official programme and application URLs);
4. whether AIMS permits deterministic or AI-assisted extraction, classification, translation and original concise summaries from those fields;
5. whether EventLink may publicly display such limited facts/summaries with attribution and links, including in a public-facing product that may later be commercial;
6. the exact attribution wording, correction/takedown procedure, retention limits and update/deletion obligations;
7. whether centre-level permission is sufficient for network-wide calls, or separate permissions must be obtained from each centre;
8. confirmation that applicant personal data and all application records remain excluded.

Do not request or use AIMS logos, photographs, brochure layouts, long text excerpts or other protected creative materials without a separate explicit licence.

A permission request is saved as a Gmail draft addressed to info@aims-cameroon.org on 1 January 2027 (draft/message ID r5524050234856817285; message ID 1a2ceb9a6366bd2a). It has not been sent; explicit approval for this separate external message is still required.

## 5. Proposed EventLink source model after approval

Treat the network as a group of distinct governed sources rather than one unrestricted source:
- AIMS Cameroon programme announcements;
- AIMS Ghana programme announcements;
- AIMS Rwanda / AIMS RIC programme announcements;
- AIMS Senegal programme announcements;
- AIMS South Africa programme announcements.

Each source must have its own source ID, approved hosts, exact operations and purpose, attribution configuration and operational state. A common connector may only be shared if AIMS authorises the same supported access method and scope for each centre.

Represent each programme/call as its own record. Keep programme type, award status, funding components, eligibility, application deadline, intake dates, study location and application route separate. Never imply that the full scholarship covers every Co-operative Master's student, every cost, or all programmes. Never infer eligibility from nationality alone.

## 6. Implementation gate

After written permission:
1. archive and review the exact permission and any technical specification;
2. register the permitted centre/source through the authenticated governance API in REVIEW_REQUIRED;
3. approve only the exact methods, operations, MIME types, hostnames, purposes and fields supported by the permission;
4. implement a dedicated adapter and deterministic extractor for the authorised interface;
5. test parsing, centre/programme distinctions, award coverage, eligibility, deadlines, attribution, idempotency and error handling;
6. configure API, worker and scheduler only after approvals;
7. verify source health, discovery, persistence, assertions, canonical projection and Akin ranking;
8. test Flutter provider attribution, programme detail and official application links;
9. expand to another centre only after centre-specific rights and settings are confirmed.

## 7. Permission request draft (prepared, not sent)

**To:** info@aims-cameroon.org
**Subject:** Request for permission and an official data access method — AIMS programme announcements in EventLink

Dear AIMS Cameroon Team,

We are developing EventLink, an opportunity-discovery platform intended to help students and early-career applicants find relevant education, scholarship, training and research opportunities and reach the official application channel.

We would like to ask whether AIMS Cameroon can authorise a limited integration of its public programme announcements into EventLink/Akin, beginning with the 2027–2028 Structured and Co-operative Master's calls.

Before implementing anything, could you please confirm:

- whether AIMS provides an official API, RSS/Atom feed, partner export, or other supported method for retrieving programme-announcement metadata;
- whether AIMS would permit EventLink to retrieve and retain only limited factual details such as programme name, centre, study level, streams, intake, eligibility, eligible countries, application dates, scholarship coverage and conditions, duration, and official programme/application links;
- whether automated extraction and AI-assisted classification or translation may be used to create concise original summaries of those facts;
- whether those limited facts and summaries may be displayed publicly in EventLink/Akin with clear AIMS attribution and direct links to the official AIMS pages, including in a product that may later be commercial;
- which technical limits, attribution wording, retention rules, correction/takedown procedures and other safeguards should apply.

We have reviewed the AIMS Network Terms and Conditions and understand that they restrict automated monitoring/copying and public display of site materials. We will not scrape, crawl, mirror, reverse-engineer the admissions portal, or begin automated collection unless AIMS expressly authorises a supported method and the intended use in writing.

We are interested only in public programme-level facts. We do not seek access to applicant accounts, application records, CVs, transcripts, references, selection assessments or any other personal applicant information. We also do not seek to reproduce AIMS logos, photographs, brochure layouts or substantial text excerpts without a separate licence.

Finally, please let us know whether AIMS Cameroon can grant permission for its own announcements only, or whether a network-level contact or separate permission from each AIMS centre is required before expanding beyond Cameroon.

Thank you for your guidance.

Kind regards,
EventLink Team
## 8. Communication status

A French permission request is saved as a Gmail draft addressed to info@aims-cameroon.org on 1 January 2027. Gmail draft ID: r5524050234856817285; associated message ID: 1a2ceb9a6366bd2a. The draft has not been sent. No external form was submitted.
