# Opportunity evidence assessment v1

**Implementation state: evidence-assessment domain/persistence, source-governance authority controls, owner-governed profile registry and administration API, and exact approved-profile binding at assessment persistence implemented locally on 27 December 2026.** This is a bounded Validation Engine foundation for docs/CONCEPTION_AGENT.md §5.11. It does not activate validation in the ingestion worker, alter canonical opportunity lifecycle states, or publish candidates.

## Contract

OpportunityValidationPolicy.evaluate() accepts:

- the exact canonical opportunity ID and version being assessed;
- the SourceFieldAssessment records for source-item versions linked to that canonical snapshot;
- an immutable OpportunityValidationRuleSet containing category, rule-set version, required fields, and critical fields;
- a field-scoped mapping from field path to the source-item IDs designated as authoritative for that field;
- an aware evaluation timestamp.

A source can be authoritative for one field and not another. The same source-item ID therefore has no global authority flag. The policy does not infer authority from a connector ID, an official-looking hostname, an acquisition permission, APPROVED governance status, or attribution metadata. The pure domain policy accepts this mapping as an input. The application persistence use case does not accept caller-supplied authority IDs: it derives the decision from the current source-governance revision and rechecks it under a row lock in the same transaction that appends the assessment.

The policy returns an immutable, version-bound OpportunityValidationAssessment. It stores the category and version of the rule set, the policy version, the overall validation state, per-field states, and exact source-item/assertion/evidence IDs. The assessment is separate from OpportunityStatus and cannot itself change CANDIDATE, REVIEW_REQUIRED, PUBLISHABLE, or ACTIVE.

A profile-bound assessment also stores the exact approved profile ID, lifecycle revision, and context key. The application persistence use case resolves that exact immutable revision from the registry at the assessment timestamp and locks the profile identity while writing. A profile revision is acceptable only if it was approved and effective at that instant and no later lifecycle revision had yet taken effect. This permits delayed persistence for an assessment genuinely evaluated before a later retirement, while rejecting evaluations made after retirement. The category, profile version, context, required field set, and every field's required/critical flags must match the stored approved revision exactly.

## Deterministic v1 rules

| Condition | Assessment |
| --- | --- |
| No explicit or inferred evidence for any required field | UNVERIFIED |
| Some required fields are supported, while non-critical required fields remain missing, inferred, or non-authoritative | PARTIALLY_VERIFIED |
| A critical required field is missing, inferred, or lacks explicit evidence from a source designated authoritative for that exact field | REVIEW_REQUIRED |
| A critical field contains conflicting explicit values or an explicitly conflicting source assessment | CONFLICTING |
| Every required field is explicit, each required field has evidence from at least one source designated authoritative for that exact field, and no field conflict remains | VERIFIED |

Different explicit values are treated as a conflict; this implementation does not rank sources by recency, authority, independence, precision, or scope to silently choose a winner. A non-critical conflict still produces REVIEW_REQUIRED. INVALID is part of the target status vocabulary but is not emitted by this evidence-only policy; structural/schema validation must establish invalidity separately.

## Category-specific rules

The rule-set value object validates normalized dotted field paths and enforces that critical fields are a subset of required fields. It is versioned and its category must match the canonical opportunity category when the assessment is persisted.

No default or production rule profile has been silently invented. The current classifier emits `SCHOLARSHIP`, `FELLOWSHIP`, `INTERNSHIP`, `TRAINING`, `BUSINESS_SUPPORT`, `RESEARCH_FUNDING`, `OTHER_FUNDING`, and `UNCLASSIFIED`; the canonical projection currently copies that value into the free-form `CanonicalOpportunity.category` field. The observed vocabulary, candidate future categories, existing fact-field paths, and unresolved profile questions are documented as a non-approved proposal in `docs/development/opportunity-validation-taxonomy-proposal-v1.md`. The actual required and critical field lists must be reviewed and approved per category and use case before the worker starts using them. A field may be critical for eligibility in one context and optional in another.

## Persistence and application boundary

Migration 0021_opportunity_validation_assessments creates an append-only assessment table with:

- a foreign key to the exact (opportunity_id, opportunity_version) canonical snapshot;
- separate category-rule and policy version fields;
- the overall status, evaluation timestamp, per-field evidence snapshot, and reasons;
- indexes for opportunity history and status/time queries.

The application command PersistOpportunityValidationAssessment checks, before inserting:

1. the canonical opportunity version exists and its category matches the assessment rule set;
2. every source item cited by a field or authority mapping belongs to that exact canonical snapshot;
3. the exact linked source-item version matches each persisted assertion version;
4. every assertion and evidence ID resolves to persisted records and matches its field/source references;
5. an authoritative field flag exactly matches a current approved governance grant for the category and field, applied only to a source item that supplied an explicit assertion for that field.

Migration 0022_source_field_authority_grants extends immutable source authorization revisions with an empty-by-default JSONB authority declaration array. The repository exposes append/read operations only; the assessment is not an editable canonical field. Migrations 0021, 0022, 0023, 0024, and 0025 have only been rendered to SQL offline for inspection. None has been applied to the active database; 0025 is the current Alembic head.

## Explicit limitations

- No worker or scheduler hook invokes the assessment use case yet. No endpoint or EventLink contract exposes assessment status.
- No category profile has been seeded or approved, and no live source-authority grant has been configured. The local owner-only profile administration API supports creating DRAFT profiles, submitting them for review, approving/replacing approved versions, retiring them, and reading current/history records. The registry remains empty until an explicit owner action creates a draft. Migrations 0023 (profile registry), 0024 (canonical assessment binding), and 0025 (Source Item assessment) have not been applied to the active database. The versioned source-authority registry and owner-only API exist, but every current source remains without field authority until an explicit governance revision declares it.
- Freshness, independence, source scope, and authority arbitration across historical versions are not ranked by v1. The caller must provide assessments for the exact source-item versions linked to the canonical snapshot; different explicit values remain conflicting.
- The page-inspection and official-provider review workflows remain distinct evidence-acquisition mechanisms. This work does not grant PUBLIC_WEB_PAGE rights or add official hosts.
- VERIFIED describes evidence coverage under the supplied category rule set and field-scoped authority decisions. It is not a legal eligibility determination, a guarantee of funding, or permission to publish. A separate lifecycle gate must decide PUBLISHABLE.
- No EU Funding & Tenders candidate is promoted by this change. The EU connector still lacks PUBLIC_WEB_PAGE permissions/host approval and REDISTRIBUTE_CONTENT permission.

## Validation performed

The focused tests cover domain assessment, field-scoped authority, profile lifecycle and administration, exact approved-profile binding, historical effective-time lookup, exact canonical/source/assertion/evidence provenance, legacy snapshot reads, persistence mapping, SQL constraints/indexes, and repository history. The combined profile/assessment/API/bootstrap/governance and Source Item validation regression set passed **218 tests**. Ruff lint passed for all backend source/tests/migrations; all 35 changed Python files passed format checks; strict Pyright using the backend project configuration reported **0 errors, 0 warnings, 0 informations**. Alembic offline SQL generation confirms 0025_source_item_validation_assessments is the sole head; no active migration, database write, or service restart is part of this slice.

## Next integration boundary

Stage A now provides the durable pre-canonical per-Source-Item validation result. Stage B must add a separate deduplication decision (create/link/ambiguous/review) and ensure only ACCEPTED_FOR_DEDUPLICATION items reach canonical projection. Stage C must then place validation and deduplication before ProjectSourceItemOpportunity in the worker, with explicit no-profile handling, cursor safety, idempotent retries, and observability. Keep the worker unchanged until those contracts are covered. Category profiles and source field grants still require explicit owner review; none are seeded. A later publication gate remains separate: do not equate ACCEPTED_FOR_DEDUPLICATION or canonical VERIFIED with PUBLISHABLE.

## Source authority is governed separately from access permission

Migration 0022_source_field_authority_grants adds an empty-by-default authoritative_fields array to every immutable source authorization revision. Existing approved sources therefore retain their existing access scope but gain no authority to attest any fact field.

A project-owner approval may now declare one or more AuthoritativeFieldGrant entries. Each entry identifies exactly one normalized opportunity category and dotted field path, states a direct-authority basis (OFFICIAL_ORGANIZER_OR_PROGRAM or RESPONSIBLE_INSTITUTION), and cites a documentary HTTPS reference. The governance API returns these declarations in current-source and history responses. Re-approval creates a new immutable revision; it does not edit prior decisions.

At assessment persistence time, the use case reads the current authorization revision for the provider behind each linked source item. The lookup uses a row lock and the authority decision is rechecked in the same transaction that appends the validation assessment. An authorization is usable only if it is APPROVED, its review date is not in the future relative to the assessment, its review deadline has not elapsed, and it contains an exact category/field grant. The grant is applied only to source items carrying an explicit assertion for that field; an inferred assertion cannot lend its provider's authority to another source's explicit assertion.

The grant basis and reference are owner-reviewed evidence, not automated proof that the issuer's legal status is valid. No live source has been granted field authority by this implementation. In particular, existing Grants.gov and EU Funding & Tenders approvals remain without authority declarations unless the project owner records a separate, explicit governance revision.


## Profile registry persistence scaffold — 27 December 2026

The profile lifecycle now has a local persistence boundary, without default or approved profile records:

- `OpportunityValidationProfileModel` stores the stable category/context/profile-version identity and current-revision pointer. `OpportunityValidationProfileRevisionModel` stores the append-only lifecycle history and the exact required/critical field lists.
- Migration `0023_opportunity_validation_profiles` creates both tables, a deferred current-revision foreign key, and a unique partial index that prevents two current `APPROVED` profiles for the same category/context. The registry is empty by design; there is no seeding step.
- `SqlAlchemyOpportunityValidationProfileRepository` supports current and historical reads, effective approved-profile lookup, initial DRAFT insertion, and append-only lifecycle transitions with row locking and compare-and-swap. Rule definitions and context cannot be changed inside a lifecycle revision.
- At the time of the initial persistence-registry tranche, the repository was exposed through CatalogUnitOfWork but no assessment binding or profile administration API had yet been added. The later sections in this document record the completed owner-only workflows/API and the exact approved-profile requirement for new assessment persistence.
- Initial targeted profile/domain/persistence/governance regression set: **114 tests passed**. This is a historical tranche count, not the final consolidated result.
- Migration 0023 has not been applied to the active database. No profile draft or approval has been inserted. No worker, scheduler, canonical status transition, publication gate, source permission, service restart, or deployment was changed.


## Owner-only profile administration API — 27 December 2026

The versioned profile registry now has application workflows and protected HTTP administration routes:

- The configured project-owner authorizer is shared with source governance. Separate VIEW, MANAGE, and APPROVE permission names are used; the default authorizer remains fail-closed if owner issuer/subject are not configured.
- Routes under `/api/v1/admin/opportunity-validation-profiles` support paginated current-registry reads, per-profile immutable history, DRAFT creation, submission to IN_REVIEW, explicit approval, and retirement. Every transition requires an authenticated actor and non-empty audit reason.
- Approving a submitted profile retires any already-approved profile for the exact category/context and approves the new revision in the same Catalog Unit of Work transaction. The unique partial database index remains the concurrency backstop.
- Request validation rejects duplicate paths and requires `critical_fields` to be a subset of `required_fields`. Responses expose the immutable rule fields and audit metadata. Dependencies return 503 when services are not installed; no unauthenticated public read/write is provided.
- Targeted profile/API/bootstrap regression set: **132 tests passed**. Backend Ruff lint passed globally; all 23 changed files passed Ruff format checks. Configured strict Pyright: **0 errors, 0 warnings, 0 informations**.
- At the time of the API tranche, no profiles were seeded or approved, and worker/scheduler invocation, assessment status endpoint, canonical status transition, and publication gate were not connected. The subsequent exact-profile-binding section below records the later change that makes a profile identity/revision mandatory for every new assessment persistence. Migration 0023 remains offline-only; no live database or service was changed.


## Exact approved-profile binding — 27 December 2026

New assessments are now bound to one immutable validation-profile revision:

- OpportunityValidationAssessment carries validation_profile_id, validation_profile_revision, and validation_profile_context_key as an all-or-none reference. The domain rejects partial bindings and malformed IDs/revisions/context keys.
- OpportunityValidationPolicy.evaluate() can receive the approved profile revision, verifies its state, effective review timestamp, and exact RuleSet equality, then copies the profile identity onto the assessment.
- OpportunityValidationProfileRepository.get_approved_version() resolves the historical effective interval: the exact revision must be APPROVED, its approval and initial recording timestamps must not follow the evaluation time, and no later lifecycle revision may already have taken effect. This permits delayed persistence for an assessment genuinely evaluated before a later retirement, while rejecting evaluations made after retirement.
- PersistOpportunityValidationAssessment refuses a new unbound assessment, resolves the exact approved profile revision inside the final catalog transaction, checks category/version/context, required-field coverage, and every field's required/critical flags against the approved rule definition, then continues the existing canonical/source/assertion/evidence and source-authority checks before append.
- The SQL snapshot includes the nullable legacy-compatible profile reference, a composite foreign key to the exact profile revision, and an all-null-or-all-present check. New repository writes reject unbound snapshots; old assessment rows with all three fields null remain readable. Migration 0024_bind_validation_assessments_to_profiles is generated offline only.
- No profile records are seeded, and none has been approved. There is still no worker/scheduler trigger; a caller must not bypass the owner-approved registry by supplying a free-form RuleSet to persistence.


## Collection-pipeline integration boundary

The current collection task still runs assertion extraction, then canonical projection, and only afterwards processes match-resolution evidence changes. Section 5.11 requires a pre-canonical validation and deduplication decision for each Source Item. The canonical-bound assessment described above is therefore a post-projection evidence snapshot, not the required per-Source-Item gate. The runtime ordering, required Source Item assessment aggregate, no-profile/cursor behavior, and staged transition are documented in docs/development/validation-engine-pipeline-integration-v1.md. Worker integration is deliberately not enabled until that separate aggregate and its retry/idempotency semantics exist.


## Source Item validation aggregate — Stage A, 27 December 2026

A separate pre-canonical assessment now exists for each exact Source Item content version:

- SourceItemValidationAssessment does not reference a canonical opportunity. It records the exact Source Item ID/version, source ID, candidate category/context, policy version, analyzer/prompt/schema versions, source-authorization revision, approved profile ID/revision/version where applicable, per-field evidence/reference IDs, stable reason codes, evaluation timestamp, and deterministic evaluation key.
- SourceItemValidationPolicy uses the same shared field-evidence aggregation operation as canonical assessment but applies conservative pre-deduplication outcomes: ACCEPTED_FOR_DEDUPLICATION, NEEDS_REVIEW, INSUFFICIENT_EVIDENCE, and NO_APPROVED_PROFILE. There is no disqualifying-rule model yet, so no REJECTED status has been invented.
- ACCEPTED_FOR_DEDUPLICATION requires explicit evidence, exact field authority, and satisfaction of every required field, with no conflicting field. Critical gaps/conflicts require review; other incomplete required evidence is insufficient. Inferred assertions never lend authority.
- EvaluateSourceItemValidation runs within one Catalog Unit of Work. It locks the Source Item identity, reads the exact persisted extraction batch and its assessed timestamps, locks the current source-authorization revision and the effective approved profile, derives authority only for explicit fields with exact grants, then appends the decision.
- Missing approved profile is a durable NO_APPROVED_PROFILE decision and is not treated as accepted. Missing extraction batch is an ordering/persistence error and is not turned into an artificial validation result.
- The repository appends immutable decisions with a deterministic evaluation key, transaction-scoped PostgreSQL advisory lock, unique index, and same-result retry handling. A same-key/different-result request is a conflict. The key captures effective authoritative field paths as well as source-governance and profile revisions so an authority expiry changes the evaluation identity even without a new governance revision.
- The snapshot stores the source ID alongside its authorization revision and uses a composite FK to the exact (source_id, version) row in source governance. It also has FKs to the exact Source Item version and exact profile revision; it has no canonical opportunity FK.
- Migration 0025_source_item_validation_assessments is offline-only and has not been applied. No source item has been automatically evaluated because the worker is not wired to this use case. No profile has been seeded or approved.

Stage A is complete as a domain/application/persistence foundation. Stage B (pre-canonical deduplication decisions) and Stage C (worker orchestration, cursor-safe retries, and observability) remain outstanding.
