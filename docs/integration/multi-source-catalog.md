# Multi-source opportunity catalog

**Implementation checkpoint:** 2026-12-27  
**State:** implemented and tested locally; deployment remains pending.

## Public contract

The existing `GET /api/v1/opportunities` response remains unchanged. Each returned item keeps its own `source_id`, `source_item_id`, metadata, classification, and attribution. EventLink's proxy and Akin tools therefore do not need a payload migration for this change.

## Source allowlist

The Agent builds the catalog candidate list from configured official JSON API connectors only:

- Grants.gov Public Opportunities API;
- European Commission Funding & Tenders Search API.

RSS sources are deliberately excluded from this endpoint because their approved access method and MIME type differ from the endpoint's `OFFICIAL_API / application/json` display check. Adding another source type requires its own explicitly designed and tested contract.

## Per-source authorization

Before reading any publication rows, `ListSourceItems` evaluates each configured source independently against the exact tuple:

`OFFICIAL_API / REDISTRIBUTE_CONTENT / application/json / opportunity_discovery`.

Only source IDs whose current governance decision permits that exact tuple are passed to the repository query. A denied source is omitted without blocking another source that is approved. When no configured source is authorized, the endpoint returns the existing 403 behavior and performs no publication query.

The EU source currently has `DISCOVER`, `STORE_CONTENT`, and `ANALYZE_CONTENT`, but not `REDISTRIBUTE_CONTENT`. It will therefore remain absent from catalog results until the owner grants that additional scope. This code change must not add the scope automatically.

## Pagination and attribution

The repository fetches one globally ordered page across only the authorized source IDs, ordered by acquisition timestamp descending and stable source/item identifiers for ties. Pagination is therefore shared across providers rather than concatenating independent source pages.

Each source adapter stores a `required_attribution` value in its source metadata. The response mapper uses that value for the item's public `attribution` field. A missing or blank attribution notice causes a fail-closed response rather than reusing Grants.gov wording for another source.

## Validation completed

- 62 focused tests passed across application policy, HTTP contract, connector settings, and SQL persistence.
- Ruff lint and format checks passed for all changed Python files.
- Full backend Pyright strict check passed with zero errors, warnings, or informational diagnostics.
- `git diff --check` passed.
- The running API was not rebuilt or restarted; the working tree changes remain local.

## Non-goals

- No extra redistribution permission is approved here.
- No official EU topic page fetch or eligibility review is performed.
- No candidate lifecycle is changed, no candidate is published, and no user-facing status is upgraded.
- EventLink's public response schema and Akin's tool arguments are not changed.
- The running API image has not been replaced. Deployment requires a separate operational decision; EU results remain excluded until `REDISTRIBUTE_CONTENT` is explicitly approved.
