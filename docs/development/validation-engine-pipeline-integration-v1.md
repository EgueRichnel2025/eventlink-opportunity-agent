# Validation Engine pipeline integration boundary — v1

**Status: ARCHITECTURAL GAP ANALYSIS / PROPOSED TRANSITION — NOT WIRED INTO THE WORKER**
**Date: 27 December 2026**
**Reference:** docs/CONCEPTION_AGENT.md, §5.11 and the surrounding Opportunity Engine flow.

## 1. Purpose

This note records the actual collection pipeline after the first implementation of evidence assessment and profile governance. It identifies the boundary that must be corrected before the Validation Engine can be integrated into source collection.

The profile registry, owner-only profile administration API, and exact approved-profile binding at canonical assessment persistence are implemented locally. They are necessary controls, but they do not yet implement the intended pre-canonical Validation and Deduplication stage.

No worker change, canonical lifecycle change, active migration, or rollout is authorized by this note.

## 2. Current runtime sequence observed in code

The current call path is in SourceConnectorTaskService._extract_source_item_assertions():

1. The task service iterates over each newly persisted normalized Source Item.
2. ExtractSourceItemAssertions.execute() runs the deterministic connector extractor and persists the assertion batch for that exact Source Item version.
3. The task service invokes ProjectSourceItemOpportunity.execute() immediately afterwards.
4. The projector reloads the assertion assessments using the exact source item ID/version and extractor analyzer/prompt/schema versions.
5. It builds an explicit-assertion map, classifies the title/metadata with OpportunityRelevancePolicy, and opens a catalog transaction.
6. It creates a CanonicalOpportunity when no canonical record is already linked to that same Source Item; otherwise it revises the linked canonical record or returns a safe no-op/stale/ambiguous outcome.
7. Only after the canonical projection does the task service call ProcessMatchResolutionEvidenceChanges.
8. The discovery cursor advances only after all post-ingestion work completes.

Consequences:

- Canonical creation/revision currently happens before the downstream match-resolution evidence-change processing.
- list_current_for_source_item() checks the existing link for the same Source Item; it is not itself a cross-Source-Item deduplication decision.
- No Validation Engine decision is consumed by the projector before it writes a canonical snapshot.
- The task service currently has no per-Source-Item validation outcome to log, persist, retry, or route for review.

## 3. Why the current canonical assessment is not the pre-canonical gate

OpportunityValidationAssessment references a CanonicalOpportunity ID and version. This is useful for recording the evidence state of a canonical snapshot, but it cannot be the primary assessment required by §5.11:

- The target stage evaluates each Source Item before an Opportunity Engine record exists.
- A new Source Item may later be rejected, merged, linked, or held for manual review; it must still have its own immutable validation result.
- A canonical snapshot may aggregate facts from several Source Items, while each contributing Source Item has its own extraction version, evidence provenance, and field-level assertions.
- Creating a canonical record merely to have an ID for a pre-canonical validation assessment reverses the required sequence and creates a lifecycle side effect before the gate.

The current profile-bound canonical assessment should therefore remain a post-projection snapshot assessment or audit artifact. It must not be presented as the per-Source-Item Validation Engine result.

## 4. Required target sequence from §5.11

The intended flow should be represented as explicit stages:

1. **Discovery and normalization:** persist a versioned Source Item with source provenance and governed acquisition metadata.
2. **Extraction:** persist a versioned assertion batch for that exact Source Item version.
3. **Classification context:** determine a candidate opportunity category and the applicable validation context. Classification is a routing signal, not proof of eligibility.
4. **Per-Source-Item validation:** resolve an effective, owner-approved profile revision; evaluate explicit assertions, inferred values, contradictions, date/URL/format coherence, critical fields, and evidence authority; persist an immutable Source Item validation assessment bound to the exact Source Item and profile revision.
5. **Validation decision:** produce an explicit outcome such as ACCEPTED_FOR_DEDUPLICATION, NEEDS_REVIEW, INSUFFICIENT_EVIDENCE, or REJECTED, with structured reasons. No profile or unsupported category must never be silently treated as ACCEPTED.
6. **Deduplication and identity resolution:** only validated candidates enter cross-Source-Item identity matching. The result must be explicit: CREATE_NEW, LINK_TO_EXISTING, AMBIGUOUS, or REVIEW_REQUIRED. This decision is separate from the field-evidence validation result.
7. **Opportunity Engine:** create or revise a canonical opportunity only after it receives an accepted validation result and a resolved deduplication decision. Canonical lifecycle transitions remain separate from validation outcomes.
8. **Optional canonical snapshot assessment:** after projection, aggregate the evidence linked to the canonical version and persist the existing OpportunityValidationAssessment as a cross-source consistency/audit snapshot if that remains useful.

The Validation Engine must not turn an AI classifier output, a source permission, an approved host, or an inferred assertion into authoritative evidence.

## 5. Proposed Source Item assessment identity

The next primary aggregate should be independent of CanonicalOpportunity:

- exact source_item_id and source_item_version;
- immutable assertion batch identity/version (or the exact assertion/evidence IDs already used by the domain);
- candidate category and validation context;
- exact validation profile ID, lifecycle revision, profile version, and policy version;
- per-field explicit/inferred/contradictory state, critical/required flags, confidence/decision metadata, and exact assertion/evidence references;
- overall validation outcome and stable reason codes;
- evaluated/recorded timestamps and an idempotency identity.

Its storage must not require a canonical opportunity foreign key. The profile link must reference an owner-approved revision that was effective at evaluation time, using the same historical interval rule already implemented for canonical assessment persistence.

An immutable revision model should support re-evaluation when the Source Item version, assertion batch, profile revision, or evaluation policy changes. It should not overwrite previous decisions.

## 6. No-profile and retry semantics

There are currently no approved validation profiles. The owner-only API can create drafts and approve reviewed rules, but it does not seed any category by default.

Before worker enforcement is enabled, the system needs a deliberate no-profile policy:

- A missing approved profile must produce an explicit non-accepted state (for example NEEDS_REVIEW / NO_APPROVED_PROFILE); it must never mean validation passed.
- The worker must distinguish a durable review/defer outcome from an infrastructure failure. A durable no-profile decision should not cause the same discovery page to be retried forever.
- Retryable failures (database, extraction persistence, concurrency) must not advance the discovery cursor until the work is safely recoverable.
- Idempotency must prevent duplicate assessments or canonical writes when the task is retried after partial completion.
- Rollout must be category-scoped and owner-controlled. Enabling one approved profile must not activate all classifier categories.
- During migration/rollout, legacy projection behavior must be explicit and observable. There must not be an accidental fail-open path that labels an unvalidated item as accepted.

## 7. Transition plan

### Stage A — Source Item validation aggregate (implemented locally)

- SourceItemValidationAssessment is independent of CanonicalOpportunity and references an exact Source Item ID/version plus its source_id.
- The snapshot records the candidate category/context, policy version, exact analyzer/prompt/schema batch, exact source-authorization revision (source ID + revision number), exact approved profile ID/revision/version when available, evidence-field outcomes, stable reason codes, evaluation timestamp, and deterministic SHA-256 evaluation key.
- SourceItemValidationPolicy reuses the shared field-evidence aggregation logic. It returns one of ACCEPTED_FOR_DEDUPLICATION, NEEDS_REVIEW, INSUFFICIENT_EVIDENCE, or NO_APPROVED_PROFILE. There is deliberately no REJECTED outcome until the domain has an approved disqualifying-rule model.
- Acceptance requires explicit and field-authorized evidence for every required field, with no conflicts. Critical gaps and conflicts route to review; other required gaps remain insufficient. Inferred values never become authoritative.
- EvaluateSourceItemValidation reads the current Source Item under row lock, loads the exact persisted extraction batch, locks the current source-governance revision and effective approved profile, derives authority for explicit fields only, and persists the decision in the same Catalog Unit of Work transaction.
- NO_APPROVED_PROFILE is persisted as a durable, non-accepted outcome rather than treated as success or raised as an endless worker retry. An absent extraction batch remains an infrastructure/order error and is not synthesized into a validation result.
- The append-only repository uses a deterministic key, PostgreSQL transaction advisory lock, and a unique constraint to return an identical previous result on retry or reject a same-key/different-result conflict.
- Migration 0025_source_item_validation_assessments creates the pre-canonical table with exact Source Item, source-authorization revision, and profile revision foreign keys; it has no CanonicalOpportunity foreign key. It was generated and inspected offline, then applied to the local Docker Compose development database on 28 December 2026. The local database later advanced to 0026_source_item_deduplication_decisions when Stage B persistence was added. No production or remote database was migrated.
- Tests cover no-profile decisions, accepted and non-accepted evidence states, field-scoped authority, exact source/profile binding, retry idempotency, source/profile/auth locks, malformed persistence snapshots, and extraction-batch reconstruction.

Stage A is a domain/application/persistence capability only. The ingestion worker is not yet invoking it; no existing Source Item has been evaluated automatically.

### Stage B — Pre-canonical deduplication decision (implemented locally, 28 December 2026)

- Added `SourceItemDeduplicationDecision` and candidate-level evidence snapshots, independently of `CanonicalOpportunity` lifecycle.
- Added explicit outcomes `CREATE_NEW`, `LINK_TO_EXISTING`, `AMBIGUOUS`, and `REVIEW_REQUIRED`, stable reason codes, exact Source Item/version and Stage A assessment binding, a versioned strategy, and a deterministic SHA-256 evaluation key.
- The use case reads only an accepted Stage A assessment. `NO_APPROVED_PROFILE`, `NEEDS_REVIEW`, and `INSUFFICIENT_EVIDENCE` produce durable `REVIEW_REQUIRED` decisions and do not trigger candidate retrieval.
- Candidate retrieval is performed before a canonical projection exists. Trusted identity comes only from explicit fields declared by the connector's `trusted_identity_field_paths`; title, category, organizer, and trigram similarity are retrieval hints only.
- `LINK_TO_EXISTING` requires exactly one current canonical target with a shared explicit trusted identifier and no unresolved alternative. `CREATE_NEW` requires no candidate or every retrieved candidate to be decisively distinct. Unresolved, stale, conflicting, or multiple same-identity candidates remain `AMBIGUOUS` or `REVIEW_REQUIRED`.
- Canonical candidates are locked in stable ID order while their current source snapshots and exact assertion batches are read. The use case never creates, revises, links, or changes a canonical opportunity.
- Added an append-only PostgreSQL repository, advisory-lock idempotency by evaluation key, candidate/proof JSONB snapshots and migration `0026_source_item_deduplication_decisions`. Migration 0026 was applied to the local Docker Compose development database on 28 December 2026. The table is empty because no production-like Source Item has been passed through the new use case.
- Tests cover the four decision paths, no-profile and missing-identity handling, ambiguous/multiple targets, retry stability, domain invariants, persistence mapping, query compilation, migration graph and schema constraints.
- The capability is callable from the application layer but is not invoked by `SourceConnectorTaskService`. No worker, scheduler, API route, canonical projection, source permission, authority grant, or publication behavior was changed.

### Stage C — Worker orchestration, cursor safety, and observability (implemented locally, 28 December 2026)

- `SourceConnectorTaskService` now resolves the candidate category using the same deterministic classifier and exact assertion batch as the canonical projector, then evaluates Stage A and Stage B before canonical projection for an explicitly enabled category.
- A `CREATE_NEW` decision invokes the existing canonical projector. A `LINK_TO_EXISTING` decision appends a new canonical snapshot containing the additional Source Item provenance; this link path does not overwrite canonical descriptive fields from the newly linked item.
- `AMBIGUOUS` and `REVIEW_REQUIRED` outcomes leave both immutable decisions persisted, skip canonical projection, and allow the discovery page cursor to advance. Infrastructure, assertion-batch, concurrency, and persistence failures still propagate; the cursor is not advanced on those failures.
- Replays reuse the deterministic Stage A/Stage B decisions. Canonical link application checks the exact Source Item version and target version under row locks, returns an already committed exact link without another revision, and raises a concurrency conflict if the selected target changed before linking.
- Structured logs expose category, Stage A status/reasons, Stage B outcome/reasons, decision IDs, selected target, projection outcome and whether each decision was newly persisted or reused. Operational dashboards/metrics and end-to-end PostgreSQL/RabbitMQ integration tests remain follow-up work.
- Added `VALIDATION_ENGINE_ENFORCED_CATEGORIES` as a comma-separated category allowlist passed to the worker by Compose. It defaults to empty; `VALIDATION_ENGINE_CONTEXT_KEY` defaults to `general`. Only `scholarship`, `fellowship`, `internship`, `training`, `business_support`, and `research_funding` are accepted. Other classifier categories retain the explicitly logged legacy path. An enabled category with no approved profile is durably held as `NO_APPROVED_PROFILE` / `REVIEW_REQUIRED`, never projected.
- No category is enabled and no profile is created or approved by this implementation. The gate remains disabled by default. Before enabling a category operationally, its required/critical field rules must be defined and the matching profile approved.

### Stage D — Canonical snapshot consistency (optional)

- Keep the existing canonical-bound assessment as an optional post-projection audit snapshot, or formally deprecate it after confirming whether downstream readers need it.
- If kept, ensure it cannot be mistaken for the per-Source-Item validation result.

## 8. Explicit non-goals of Stage C

- Do not enable any validation category in the live worker by default.
- Do not create or approve any category profile as part of the worker integration.
- Do not decide the required/critical field lists for scholarship, fellowship, internship, training, business support, or research funding.
- Do not change source permissions or field-authority grants.
- Do not change canonical opportunity status or publication behavior.
- Do not apply migrations 0023–0026 to a production or remote database without a separate migration review; the local development database is already at revision 0026.

## 9. Current implementation boundary

As of this note:

- The profile lifecycle, registry, owner-only administration API, and exact approved-profile requirement for new canonical assessment persistence exist locally.
- Stage A now exists locally as a pre-canonical SourceItemValidationAssessment, conservative policy, transactional application use case, extraction-batch read path, idempotent append-only repository, and migration 0025.
- Alembic migrations 0023–0026 were generated and inspected offline before being applied to the local Docker Compose development database. The local active database is at revision `0026_source_item_deduplication_decisions`. This does not constitute a production or remote deployment.
- No profile has been seeded or approved. If a category is explicitly enabled before its profile is approved, Stage A persists `NO_APPROVED_PROFILE` and Stage B persists `REVIEW_REQUIRED`; projection remains blocked for that item.
- Stage C is wired locally in `SourceConnectorTaskService`. The default empty category allowlist preserves the logged legacy projection path. Explicitly enabled categories follow extraction → category routing → Stage A → Stage B → canonical create/link or durable hold.
- Canonical cross-Source-Item linking appends provenance through a versioned canonical revision and does not merge descriptive fields from the newly linked Source Item. Exact source and selected target versions are checked before mutation.
- Compose passes `VALIDATION_ENGINE_ENFORCED_CATEGORIES` and `VALIDATION_ENGINE_CONTEXT_KEY` to the worker; no value was enabled in the local deployment. No category/profile is active.
- Remaining Stage C follow-up: run dedicated PostgreSQL integration tests against a reserved `_test` database, add operational counters/metrics and dashboarding, and perform a separate rollout review before enabling an approved category.
