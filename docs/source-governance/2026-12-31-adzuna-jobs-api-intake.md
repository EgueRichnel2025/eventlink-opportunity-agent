# Adzuna Jobs API — intake and governance gate

**Review date:** 31 December 2026
**Candidate:** Adzuna Jobs Search API
**State:** REVIEW_REQUIRED / NOT CONFIGURED / NOT INGESTING
**Implementation:** not started

## Decision

Adzuna is the next candidate in the 31 December remote-jobs provider batch. Register it for governance review only. Registration is not approval and must not trigger HTTP access, persistent storage, catalogue projection, or display.

Official API root: `https://api.adzuna.com/v1/api`
Search endpoint pattern: `/jobs/{country}/search/{page}`
Authentication: mandatory `app_id` and `app_key` query parameters; request JSON with `Accept: application/json`.

The official OpenAPI specification currently restricts the country path to `gb`, `us`, `at`, `au`, `be`, `br`, `ca`, `ch`, `de`, `es`, `fr`, `in`, `it`, `mx`, `nl`, `nz`, `pl`, `sg`, and `za`. **Benin (`bj`) is not supported.** South Africa (`za`) is the only listed African market. Treat Adzuna as an optional South-African/remote-job source, not a Benin jobs source; remote eligibility for a Beninese applicant must still be stated by the employer listing.

Official references:
- API OpenAPI specification: https://developer.adzuna.com/swagger/spec/test2.json
- API overview: https://developer.adzuna.com/overview
- Search documentation: https://developer.adzuna.com/docs/search
- API Terms of Service: https://developer.adzuna.com/docs/terms_of_service
- Developer registration: https://developer.adzuna.com/signup

## Critical terms gates

The published API terms permit publishing Adzuna ad listings. They expressly state that displaying listings on a publicly accessible website/app without charging users, with Adzuna attribution and Adzuna links, does not require a commercial licence. They also expressly require a commercial licence for listings shown behind a login or paywall, full job descriptions, commercial analysis, vacancy-count/salary aggregates, resale, and sales prospecting/lead generation.

The terms further say that organisations may evaluate commercial use for up to 14 days before obtaining a commercial licence, and evaluation data cannot be used for ongoing work without a licence. The developer signup success page currently describes a pending-activation tier of 25 test calls; full API access requires a plan selection. Do not treat the test tier as authorization for ongoing ingestion.

Every displayed advert must carry the word `Adzuna` as a visible label at least 116 x 23 pixels, hyperlinked to `https://www.adzuna.co.uk` or the relevant local Adzuna domain. Live listings must be refreshed regularly and closed jobs removed.

**Activation blocker:** confirm whether the intended EventLink/Akin listing surface is publicly accessible without login or paywall. If it is behind user authentication, obtain and review a commercial licence before any ongoing use. No paid plan or licence is assumed.

## Technical handling requirements if approved

- Never print, commit, place in `.env.example`, or expose `app_id` / `app_key` in user-visible output.
- Since Adzuna requires credentials in query parameters, redact them from HTTP logs, exception messages, traces, metrics, and request diagnostics. Do not enable request-URL INFO logging for this connector.
- Use only the official HTTPS API host `api.adzuna.com`, fixed country allowlist, bounded page size, timeout, response-size cap, and redirects disabled.
- Persist only metadata required to display the Adzuna listing under its terms. Do not retain or display full job descriptions; the search API provides a description snippet.
- Preserve the exact API `redirect_url` and route users through Adzuna; do not replace it with an employer/ATS link.
- Do not calculate vacancy counts, salary aggregates, or use Adzuna data for commercial analysis without a licence.
- Do not train or fine-tune models on Adzuna data. No generative description analysis is enabled by this intake.
- Refresh live listings regularly and remove closed listings; define a verified availability strategy before activation.
- Do not infer Benin or any other country eligibility from the API market code or a generic remote label.

## Governance registration

Register only this pending review record through the authenticated owner workflow:

`POST /api/v1/admin/sources`

```json
{
  "source_name": "Adzuna Jobs Search API",
  "change_reason": "Register the official Adzuna Jobs Search API for governance review only. No API calls, storage, analysis, catalogue publication or ongoing use are authorized until the applicable plan and terms are confirmed, the exact usage scope is approved, and any required commercial licence is obtained."
}
```

After registration, keep the source `REVIEW_REQUIRED`. Do not call `/approve` until the EventLink display-access model and the applicable Adzuna plan/licence are confirmed. If approval later becomes appropriate, approve only the exact operations and fields supported by the written terms; do not assume `ANALYZE_CONTENT` permission.

## Credential onboarding

Create one Adzuna developer account at `https://developer.adzuna.com/signup`, verify the email, and retrieve the application ID and key in the account dashboard. Do not paste either value into chat. Add them to the private deployment secret only after the provider terms gate is resolved. The official docs require both values as query parameters on API requests.

## Current state

- No Adzuna source record has been registered by this intake.
- No Adzuna credentials are configured.
- No Adzuna HTTP requests have been made.
- No Adzuna job data has been stored or published.
- No code, migrations, compose settings, or runtime jobs have been added for Adzuna.
