# RE-04 — Independent architecture, contracts and phase gates

## Mission
Prove a waste-to-recycling process: capture evidence → identify likely material → triage risk → deduplicate location → request pickup → verify handoff → reconcile weighed diversion. Target *Theme: Rethinking Waste*, with measurable impact central rather than appended.

## Independent design
```text
React/TypeScript citizen + operator UI [planned]
       |
FastAPI API (typed contracts, idempotency, audit)
       |--- Image intake + moderation [planned]
       |--- Material assessment policy [Phase 1 baseline]
       |--- Vision provider port: YOLO / vision LLM [planned]
       |--- Geo report/grouping domain [Phase 3]
       |--- Recovery job and assignment state machine [Phase 4]
       |--- Evidence/receipt validator [Phase 5]
       |--- Impact aggregates (measured vs estimated) [Phase 6]
       |
MongoDB: reports, observations, clusters, pickups,
         evidence, recovery receipts, metrics [planned]
         geo 2dsphere index on reports.location
       |
Object storage and queue adapters [planned]
```

**Technology precision:** MongoDB's `2dsphere` index is an alternative to a PostgreSQL/PostGIS spatial stack, **not** `PostGIS/2dsphere` together. Start with MongoDB and GeoJSON, introduce PostGIS only if needed. No integration is claimed yet.

## Data contracts (target)
- `WasteReport`: ID, reporter, evidence object keys and hashes, GeoJSON Point, claimed category, consent, status and timestamps.
- `ModelObservation`: provider, model+version, category, calibrated score, boxes, inference time, request ID, source hash.
- `WasteAssessment`: candidate material, confidence, contamination, applicable locality recycling policy, manual-review reason.
- `SiteCluster`: canonical ID, geo center, report IDs, merge history, version, evidence corroboration.
- `PickupJob`: scheduled collector, request/accept/collect/deliver events, evidence hash chain, idempotency key.
- `RecoveryReceipt`: material type, gross/tare/net kg, scale/collector identity, recycler acknowledgement, verification status.
- `ImpactRecord`: measured diverted kg from verified receipt, estimated impact with factor source/version, never interchangeable.

## State transitions (proposed)
`reported → triaged → assigned → accepted → collected → delivered → receipt_verified → closed`.
Alternate terminal or branch states: `needs_review`, `rejected`, `cancelled`, `disputed`.
Must reject skipped transitions, repeated assignments and duplicate receipt credit.

## Phase acceptance criteria
1. **Detection:** real image → reproducible model response with model version; if model absent fail explicitly or label fixture output. Capture per-class precision/recall on an external held-out set before claiming accuracy.
2. **Material / recyclability:** classify with per-city policy; reject ambiguous, hazardous and contaminated edge cases to review.
3. **Geospatial:** GeoJSON, `2dsphere`, boundary checks, duplicate candidate search with meters-accurate distance, concurrent merges.
4. **Recovery:** job assignments with RBAC, optimistic locking and idempotency. No real collector assumed.
5. **Verification:** photo before/after plus validated collector/recycler receipt; similarity alone does not prove recycling.
6. **Impact:** compute kilograms only from receipts; carbon *estimate* from sourced factor with units and uncertainty.
7. **Tests:** unit, API contract, concurrent/duplicate, failure-injection and one fully runnable end-to-end scenario.
8. **UI:** only after contract and core logic pass; explicit evidence and confidence states.
9. **Deployment:** secure CORS, secret management, audit logs, documented commands; demo and public source.

## Build now
Initial backend exposes `/healthz` and `/v1/assess`. Assessment uses **user-supplied observations** to test deterministic policy (not image inference). A real model adapter is a Phase 1 follow-up and must be wired server-side, never trusted from a browser-supplied `model` field.

## License and provenance
This document is original system design informed by the supplied AGPL-3.0 JunkSnap study. No covered implementation is copied. Track real work, keep attribution, and verify hackathon existing-work rules.
