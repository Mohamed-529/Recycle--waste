# RE-04 | Phase execution contracts

Goal: evidence-backed material recovery, from waste report to weighed recycling receipt. This is the executable phase index; [architecture rationale](re-04-architecture.md) remains supporting context. Proposed thresholds are configurable, not validated accuracy claims.

## Layout
Existing baseline: backend/app/main.py, domain.py, tests/test_assessment.py.
Add only as needed: backend/app/{api,services,models,db,repositories}/; config.py; backend/tests/; frontend/ (Phase 8 only).
Keep /healthz and /v1/assess compatible and clearly manual-only until server inference is configured.

## Phase 1 — Waste detection
POST /api/detect accepts validated image uploads with byte/pixel limits. Run locally configured ONNX YOLO with explicit label mapping, preprocessing, NMS and model/version provenance. Response: detections (label, confidence, bbox), waste_present, model_version, evidence_type. Missing/incompatible model: explicit 503 or review state, never synthetic success. Test injected detector + invalid image, empty output and missing weights. Live smoke with real compatible weights; document evaluation dataset and metrics before accuracy claims.

## Phase 2 — Material and recyclability
Map supported detector classes to plastic, metal, paper, glass, organic, e_waste, mixed or unknown. Use versioned locality policy, contamination/ambiguity check and advice. Return recyclable true/false/null, review reason and provenance. Photo-derived weight is nullable or labeled estimate with method; never call it measured. Preserve manual assessment endpoint. Test unknown, contaminated, hazardous and conflicting evidence; repeat real inference smoke.

## Phase 3 — Geospatial sites
POST /api/sites/report validates consent, GeoJSON lon/lat, evidence hash and privacy-safe media; GET /api/sites/nearby returns bounded GeoJSON. MongoDB 2dsphere radius search (initial 30m) plus geohash-7 for optional candidate partitioning; include adjacent cells near boundaries. Merge only compatible evidence and calibrated embedding similarity (initial 0.82, configurable); absent evidence requires review. Idempotency and atomic updates prevent concurrent duplicates. Test coordinate bounds, cell edges, concurrent reports and real Mongo spatial query.

## Phase 4 — Recovery workflow
PATCH /api/sites/{site_id}/status requires authenticated actor and role. Canonical path: REPORTED -> TRIAGED -> ASSIGNED -> ACCEPTED -> IN_TRANSIT -> COLLECTED -> DELIVERED -> RECEIPT_VERIFIED -> VERIFIED; explicit REJECTED/CANCELLED/NEEDS_REVIEW/DISPUTED branches. Persist audit events, optimistic version, idempotency key and collector identity. No real dispatch claim without integration. Reject skipped or unauthorized transitions; enforce duplicate prevention.

## Phase 5 — Cleanup and recovery verification
POST /api/sites/{site_id}/verify-cleanup accepts after-image plus eligible recovery evidence. Validate site/location/time, evidence hashes, same-scene consistency and reduced waste evidence. Low model confidence, changed scene or missing evidence -> review. Zero detections and embedding change alone are insufficient. Require validated unique recycler/collector receipt (gross, tare, net kg, accepted material, acknowledgement) before receipt verification and final VERIFIED. Test wrong scene, reused images/receipts, uncertain model and replay.

## Phase 6 — Impact
GET /api/impact/summary aggregates verified unique recovery receipts by accepted material; report measured diverted kg separately from modeled CO2e and volume. Version source factors (e.g. EPA WARM), geography, baseline, unit conversions and uncertainty; unsupported factor -> null, not invented. Only label verified real outcomes when actual receipts exist. Seeded demo receipts clearly labeled. Test deduplication, units, rounding, unsupported factors and empty data.

## Phase 7 — End-to-end acceptance
Run unit and API tests, full report -> merge -> assign -> accept -> collect -> deliver -> receipt -> verify -> impact lifecycle; include auth, retry, concurrency and failure injection. Use injected repositories for unit tests and real disposable MongoDB for spatial/atomic integration. No claim of production readiness until real model and database gates pass. Record command, result, evidence and blockers in phase-status.md.

## Phase 8 — UI (after 1–7 gates)
React strict TypeScript, Vite, Tailwind, MapLibre: report upload, map, review evidence, role-based collector board and impact dashboard. Connect actual API, loading/error/empty states, accessible controls and mobile layouts. Clearly label demo data and estimated impact. Browser E2E against backend; no cosmetic-only flows.

## Phase 9 — Release
Dockerfiles, compose, environment example, model acquisition instructions, secret-safe configuration, pinned dependencies and clean product README. Run reproducible clean startup plus health, real-model and Mongo checks, security checks, smoke demo. Preserve notices; prepare public repo, 2–3 minute video and specific waste-impact measurement paragraph.
