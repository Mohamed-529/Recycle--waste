# RE-04 — Waste recovery platform

## Product and pilot boundary

Launch with one service area, one collector organization, one recycler and two materials with written acceptance rules. Capture → detect → classify → assess local acceptance → resolve hotspot → assign → confirm pickup → verify receipt → report accepted mass. Uncertain, contaminated, hazardous and unsupported loads go to an explicit review or specialist referral state. Residents see status and approximate locations. Staff see only evidence and exact locations required for their role.

| Concern | JunkSnap | Recovery platform |
|---|---|---|
| Primary outcome | Civic evidence, site clearance and letters | Auditable recycler-accepted kg by material, location and period |
| Client | React/Vite and Tauri Android, optional edge inference | React/TypeScript responsive capture and staff console with server inference |
| Backend | Fastify API and workers on EKS plus Python ML | FastAPI modular monolith, Python worker and model adapter in separate processes |
| Spatial | DynamoDB geohash and in-worker coordination | MongoDB GeoJSON, 2dsphere and serialized pilot hotspot resolution |
| Trust | AI gates and community quorum | Calibrated abstention, scoped human review, chain of custody and mass reconciliation |
| Media | Private originals and public blurred derivatives | Private quarantine, scoped reviewer access and expiring derivatives |

## Services and contracts

React uploads directly to private object storage through short-lived grants from FastAPI. Finalization checks tenant, owner, size, bytes, immutable object version and file type. Decoder runs with CPU, pixel and time limits, strips EXIF and creates a sanitized derivative. A durable worker consumes jobs leased from MongoDB. Store a job or outbox event in the same transaction as the versioned business transition. A job keyed by (entity, stage, input revision) has attempt, next run, lease expiry and fencing token. Each consumer commits only against its active lease and expected state. Back off transient errors, park permanent failures, and expose manual replay with audit. Production needs a replica set. Run API, worker and storage under separate scoped identities.

The existing [phase execution specification](re-04-spec.md) is authoritative for initial /api routes. The /v1 contracts in the roadmap describe the longer-term resource model for architecture review. Keep /healthz and /v1/assess compatible. JSON is the default for management calls and the media payload uses raw bytes or multipart as defined by the entry point. OIDC access tokens map to server-side memberships for resident, dispatcher, collector, recycler and verifier. Every resource access checks organization and actor scope. Mutations accept an idempotency key scoped to actor and action. Resending the same payload returns the earlier result. A different payload for the key returns 409. Concurrent state changes require the current revision and return 409 on stale writes. Return actionable validation errors and opaque IDs. Use 202 for queued processing, 422 for invalid state-independent input and 404 for inaccessible private entities. Paginate public views and strip precise coordinates, object IDs and subject IDs.

## Data and state

| Collection | Key data and indexes |
|---|---|
| evidence | Owner and organization, purpose, status, immutable object version, digest, private derivative, retention deadline and legal hold. Unique scoped upload ID. |
| reports | Reporter, evidence, GeoJSON Point [longitude, latitude], accuracy, capture time, assessment and model revision, hotspot link. Separate private and public projections. |
| hotspots | Tenant, type, active window, representative point, anchor/site geometry and revision. Compound tenant/status/location 2dsphere for candidate queries. |
| facilities and policy | Facility ID, service area, GeoJSON coverage, accepted material/conditions, version, source, valid-from/to and reviewer. |
| assignments | Hotspot, collector, facility, expected materials, route status, pickup evidence and revision. Partial unique active assignment per hotspot. |
| receipts | Facility-issued external ID and issuance time, assignment, evidence, material lines, net accepted kg, reject kg, decision and verifier. Unique facility/external ID. |
| ledger | Versioned material mass entries, receipt and line IDs, correction links, actor and methodology. Unique source event/line key. |
| jobs, audit and memberships | Durable work, actor decisions and role grants. Unique job key and event ID, index ready/lease time, scoped membership lookup. |

Report states are uploaded, analyzing, review, accepted or rejected. Accepted reports link to a hotspot or await dedup review. Assignment states are offered, accepted, pickup review, picked up, receipt review, closed or cancelled. Evidence can independently be pending, accepted or rejected. A failed pickup or rejected receipt can return for correction without rewriting earlier evidence. A hotspot can reopen for a new collection cycle. Business transitions, actor identity, reason, timestamp and revision are recorded together.

## Decision details

- Detection adapter returns normalized boxes, labels, raw scores, elapsed time and model/dataset lineage. Assess calibration on a disjoint local holdout. Treat a confident detector output as evidence about visible material only. Assessment combines reviewed material, observable condition and versioned local facility rules. Missing or expired rules return unknown.
- Query GeoJSON candidates using a capped pilot radius. Include accuracy and recency in the comparison and use perceptual similarity only when the image versions and feature spaces match. Review ambiguous results and allow audited split/merge. Serialize shortlist and writes with a per-service-area lease and fencing revision. Partition across areas after boundary behavior is tested. Preserve evidence for each report when linking.
- Dispatch uses hard constraints first (service-area overlap, accepted materials, capacity, availability and permitted load). Rank eligible collectors by estimated pickup time and workload, with an opaque ID tie break and human override. Atomically claim one active assignment and expire offers.
- Pickup review checks linked before/after views, location accuracy, time sequence and collector identity. Use image comparison as a review aid. Recycler verifies source receipt and each line, reconciles duplicates and mass discrepancy, and records accepted and rejected mass separately. A collector cannot approve their own receipt. Multi-assignment receipts require explicit line allocation before ledger recognition.
- Measured accepted kg is the sum of verified net accepted line mass plus signed corrections within the filter window. Show pickup kg and known rejected kg separately. Diversion rate requires a defined denominator for all material handled and consistent scope. Estimated avoided emissions equal compatible verified tonnes × (baseline factor − alternative factor). Store geography, year, version, units and applicability. Suppress estimates when no local factor applies. EPA WARM is illustrative for compatible US baselines. [EPA methodology](https://www.epa.gov/system/files/documents/2023-12/warm-background_v16_dec.pdf)
- Encrypt transport and storage, strip metadata, redact derivatives, gate access, log grants and reads, expire raw evidence by policy, and model tombstones and revocation through public and private caches. Keep precise locations and receipt images out of analytics. Backups, restore drills, queue alerts and per-stage latency/cost counters are pilot gates.

See [MongoDB geospatial queries](https://www.mongodb.com/docs/manual/geospatial-queries/) and [phase contracts and acceptance gates](implementation-roadmap.md).
