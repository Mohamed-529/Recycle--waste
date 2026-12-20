# RE-03 — Risks, gaps and opportunities

These are architecture tradeoffs and product-scope observations from the supplied JunkSnap archive, **not** claims that JunkSnap fails or lacks quality.

| Topic | Evidence | Consequence for our prototype | Proposed response |
|---|---|---|---|
| Cloud coupling | README architecture uses EKS, S3, SQS, Cognito, DynamoDB, Bedrock, Rekognition, Location, CloudFront and ALB. | Cost and credential requirements complicate a short hackathon demo. | Local-first API with optional provider adapters, later hosted worker. |
| Verification latency | `stacked_verifier.py` invokes detector signals then a vision judge on every case; each external service can fail. | Serial inference / network requests can delay results. Timing not benchmarked. | Async task status, cost budget, deterministic retry and explicit manual-review fallback. |
| Conflicting models | `combiner.py` and `vetoes.py` handle disagreement and vetoes. | A single confidence number can hide uncertainty. | Preserve per-signal evidence and calibration provenance; never claim accuracy without evaluation. |
| Community threshold | README requires 10 distinct people to verify a site. | Sparse adoption may slow action in a pilot. | Decouple immediate low-risk collection triage from higher-trust verification; protect against Sybil abuse. |
| Repeated reports | 20 m / 40 m distance and 0.88 similarity thresholds documented. | GPS drift and photos from opposite sides of a street may break simple grouping. | Spatial index plus distance gate, image evidence when available, idempotent merge tests. |
| Geography | README describes some ward maps as unreviewed/unavailable; Jodhpur pilot. | Ward accuracy cannot be assumed elsewhere. | Chennai pilot with geospatial accuracy flags; never invent ward attribution. |
| Outcome focus | Original process follows civic reports, cleanup and escalation. | Material recovery, chain-of-custody and weighed recycling are separate product needs. | Collection jobs, collector acknowledgement, recycler receipt and measured diversion metrics. |
| Environmental metrics | Our proposed CO2 savings are not demonstrated by archive. | Estimated metrics could be mistaken for verified outcomes. | Mark estimates separately, document factors and require weighed receipts for measured kg. |
| License | `LICENSE` is AGPL-3.0. | Renaming copied code doesn't change license obligations. | Independent implementation; cite architecture inspiration; reassess before reuse. |

## Non-negotiable integrity
- A seeded demo is labeled **demo data**, never live city or collector evidence.
- Client-supplied material labels are **not** actual ML inference.
- No inferred carbon savings presented as measured.
- No automated civic filing or real dispatch without user approval and integrated service.
- Model benchmark, sponsor integration and live recycling rate must remain unverified until tested.

## Build risks
1. Biggest: no trained material recognition weights or labeled evaluation set is shipped with this new repository.
2. Next: deployment secrets and MongoDB configuration can block integration.
3. Next: deduplication concurrency needs atomicity and idempotency in production.
4. Next: physical recovery requires real people and receipts, not an on-screen status toggle.

## RE-03 recommendation
Prioritize a working, deterministic **classification policy + recovery state machine + evidence journal** and a narrow real vision adapter. Defer expensive infrastructure and impressive-but-unmeasured sustainability claims.
