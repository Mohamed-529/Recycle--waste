# RE-01 / RE-02 — JunkSnap architecture and algorithm study

## Evidence scope
Inspected the supplied `JunkSnap-main.zip` locally. Statements under **Observed** refer to files in that archive; these are not claims that the original cloud deployment is currently reachable. No original code has been transferred into this repository.

## Observed architecture
- `README.md`: React web / Tauri Android, Cognito auth, presigned S3 original upload, private originals and blurred media, CloudFront → ALB → EKS API, SQS worker, ML service and scoring CronJob, DynamoDB and Amazon Location. Server is TypeScript; model service Python.
- `backend/server/src/`: domain, ports, services, adapters and handlers. This is a ports/adapters arrangement with explicit infrastructure seams.
- `backend/ml/src/ml/`: handlers, domain, services and adapters. The service accepts a verification case, collects signals, calls a vision judge, combines scores, applies purpose-specific review/veto and emits an auditable outcome.

## Observed report flow
1. User captures a geo-tagged photo or up-to-60-second scan; S3 presigned upload and report creation; offline retry and server-side extraction of video frames are documented in `README.md`. Components include `S3ScanUploadSigner.ts` and `FfmpegVideoFrameReader.ts`.
2. Moderation rejects unsuitable images and protects bystanders; geofence lives in `adapters/moderation/TurfGeofence.ts`. Coordinates are checked with Turf point-in-polygon and a configurable near-border margin.
3. `services/stacked_verifier.py`: iterates detector signals, logging recoverable provider failures; invokes the vision judge for every case, combines signals, constructs veto evidence, applies purpose rules and records decision metadata. If every detector fails, an external-service failure is propagated rather than fabricating a score.
4. `services/combiner.py`: fallback fixed signal weights are Rekognition 0.4, YOLO 0.3, embedding 0.3, judge 0.6; divides weighted score by sum of active weights. A 0.5 spread indicates signal disagreement. For trained waste-dump/no-bin claims `README.md` documents a separate logistic-regression meta-learner.
5. `domain/vetoes.py`: structured judge NO or unusable triggers veto unless a trained YOLO signal is >=0.5, in which case review goes to community check. A judge UNCERTAIN asks reporter confirmation; low detector support threshold is 0.2. These are original study findings, **not** thresholds validated for our product.
6. README documents first model-passed report creates a provisional site. Same-kind reports within 20 m merge; 20–40 m require image cosine similarity >=0.88. Site verification requires ten distinct people, not simply a model. `scripts/sameSpot/GroupMerger.ts` performs idempotent merger, vote movement, report relinking and safe retirement of duplicate records.
7. `adapters/sites/NgeohashCells.ts` uses ngeohash precision 4 to cover bounding boxes. Geographic boundary lookup and elected-seat mapping are in the location workflow.
8. README documents cleanup photo submission and area scoring every 15 min; letters based on checked official text, using template fallback when model claims fail provenance checks.

## Original product positioning
JunkSnap is primarily a **civic waste reporting, verification and escalation** product, with community-backed geospatial incident records. It is not evidenced as an end-to-end weighed-material recovery logistics platform.

## Source evidence
- `JunkSnap-main/README.md` sections: How a report flows, Architecture, ML, Field run.
- `backend/ml/src/ml/services/stacked_verifier.py`, `combiner.py`, `vision_judge.py`
- `backend/ml/src/ml/domain/vetoes.py`
- `backend/server/scripts/sameSpot/GroupMerger.ts`
- `backend/server/src/adapters/sites/NgeohashCells.ts`
- `backend/server/src/adapters/moderation/TurfGeofence.ts`

## Reuse boundary
Extract patterns: ports/adapters, independently checkable evidence, fail-closed routing, deduplication, auditability. Do not copy class/function names or source implementation into the new product. Cite the study and observe original AGPL-3.0 if any covered material is used.
