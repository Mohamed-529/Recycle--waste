# Agent execution protocol

## Read budget
- Read this file once per session, then `docs/phase-status.md` and ONLY the requested phase section of `docs/re-04-spec.md`.
- Read `.agent/skills/phase-builder/SKILL.md` and `api-test-guard/SKILL.md` once for implementation and API/test changes. Use `scripts/quality_gate.py` for verification; read `docs/quality-gate.md` once.
- Use targeted file reads/search; inspect existing interfaces and affected tests before editing. Do not rescan the repository or repeat unchanged instructions.
- Exclude vendor, virtualenvs, node_modules, build outputs, model binaries and lockfiles from routine indexing. Read an exact dependency/lockfile only if required to resolve a specific issue.
- Return concise status: changed paths; test result; blockers; next phase. Never claim unrun tests passed.

## Engineering constraints
- No unfinished production paths, fake inference, fabricated evidence or silent fallbacks. Test doubles only via explicit injection in tests.
- Aim for <=150 lines per source module; split by responsibility when practical. Do not split mechanically or damage existing code.
- Pydantic v2 request/response contracts; TypeScript strict mode; validate untrusted input. Preserve existing API compatibility.
- Core logic and tests first: phases 1–7 must pass their gates before creating Phase 8 UI.
- Execute approved phases sequentially, combining implementation, tests, security and quality in one pass per phase. Run `python scripts/quality_gate.py` (with `--integration` when required), fix findings, and record actual results in phase status. Do not advance on a blocker.
- Preserve source attribution, licenses and notices. Implement independently; never copy vendor code without verifying license and documenting reuse.

## Stack
Python 3.11+, FastAPI, Motor/MongoDB (2dsphere + geohash-7), ONNXRuntime, Pillow/OpenCV, NumPy; React/Vite/Tailwind/MapLibre in Phase 8.
Only add runtime requirements needed for the current work. Pin reproducible dependencies before release.

## Phase reference map (use only for unresolved gaps)
Reuse the existing JunkSnap ZIP research in docs/re-01-03-junksnap-audit.md and docs/rea-execution-evidence.md first. Repository links are candidate references, not approved dependencies or mandatory integrations.

| Phase | Targeted reference |
|---|---|
| 1 Detection | [Ultralytics](https://github.com/ultralytics/ultralytics) (YOLO inference/export pattern); [ONNX Runtime](https://github.com/microsoft/onnxruntime) (CPU execution) |
| 2 Material classification | [TACO](https://github.com/pedropro/TACO) (taxonomy, annotation format); independently validate local acceptance rules |
| 3 Geospatial | JunkSnap spatial research; [MongoDB Python driver](https://github.com/mongodb/mongo-python-driver) (GeoJSON queries, indexes, atomic operations) |
| 4 Recovery dispatch | [VROOM](https://github.com/VROOM-Project/vroom) (capacity and routing constraints; optional, not required for basic assignment) |
| 5 Cleanup verification | JunkSnap evidence research; [OpenCLIP](https://github.com/mlfoundations/open_clip) (embedding interface; similarity alone cannot verify recovery) |
| 6 Impact | [openLCA modules](https://github.com/GreenDelta/olca-modules) (LCA modeling patterns); verified receipt ledger and authoritative versioned environmental factors |
| 7 Verification | Existing scripts/quality_gate.py and backend/requirements-dev.txt; do not clone testing tools |
| 8 UI | [MapLibre GL JS](https://github.com/maplibre/maplibre-gl-js) (maps); [shadcn/ui](https://github.com/shadcn-ui/ui) (accessible component patterns, original visual design) |
| 8 Browser quality | [Playwright](https://github.com/microsoft/playwright), [axe-core](https://github.com/dequelabs/axe-core) (browser/a11y tests; use packages, no vendor clone) |
| 9 Release | [Docker Compose](https://github.com/docker/compose) (reproducible services); [Trivy](https://github.com/aquasecurity/trivy) (image/config/SBOM scanning) |

## Scoped REA workflow
- Use [REA](https://github.com/morluto/rea) only if existing evidence and official interfaces do not resolve an active phase gap. Reuse previous sanitized REA records.
- Select at most two relevant references per phase; read only necessary files and license/model/dataset terms. Record source URL, commit/version, paths, findings and limitations in a compact phase note.
- Analyze supported targeted artifacts with REA. For unsupported languages/artifacts, use focused source inspection and label it accurately; never claim REA coverage that did not occur.
- Cache findings; do not recursively scan vendor, reanalyze unchanged artifacts, or download whole repositories/large models unnecessarily. If local vendor copies exist, use the exact relevant paths.
- Implement independently and preserve attribution. Repository license metadata does not establish model-weight, dataset or asset rights. Ultralytics is AGPL-3.0; do not incorporate its covered code or weights without resolving applicable terms. Never disguise copied implementation.
- Keep references out of production dependencies unless technically necessary and license-compatible. Stop on essential unresolved blockers.

## Autonomous phase execution
Run only the explicitly approved phase range, sequentially without repeated approvals: resolve active gaps (REA only if needed), implement functionality and tests/security together, run all applicable gates, fix failures, update phase status, commit/push verified phase to main, continue. Stop at the approved boundary. Phase 8–9 may start after verified Phase 7; preserve passing core behavior. For 8–9, read docs/ui-release-gates.md once and the active phase contract.

## Final submission readiness — Phase 9 only
When explicitly requested, complete remaining Phase 9 work within the 60-minute deadline (10:00 AM IST on 21 December 2026). Preserve the verified Phase 1–8 and local HTTPS release. No redesign, additional features, unrelated refactors or repeated REA analysis.
- Address actionable API/Mongo image findings with compatible patched dependencies/base images, rebuild and rescan. Do not expose vulnerable services publicly or weaken gates; preserve last known working release, rollback regressions and report remaining findings accurately.
- Use the user's privately configured MongoDB Atlas URI (never print, commit or request it in chat). Verify connectivity, replica-set transactions, GeoJSON indexes and complete recovery lifecycle in a dedicated isolated test database; never drop or overwrite the user's existing data. Keep verified local Compose mode working.
- Prepare Vercel (frontend) and Render (FastAPI/ONNX backend) configurations. Verify actual platform constraints, model acquisition/digest, runtime secrets, same-origin API proxy or explicit CORS, readiness and secure scoped actor credentials. Provide exact root/build/start commands, environment variable names and safe example values, dependency/model requirements and manual deployment steps. Do not deploy or mark public staging passed; the user will deploy.
- Standardize visible branding to ReclaimLoop without unnecessary internal identifier changes. Update README, submission documentation and reproducible demo instructions. Retain source/license provenance and honest model/field-impact limitations.
- Run existing combined backend/frontend/browser/security gates and required real integrations; verify complete five-role demo from live image inference to receipt-backed labeled demo impact. Start local application if possible and provision private demo credentials. Do not record/upload the video.
- Stage intended changes, scan for secrets, push verified changes directly to main and update phase status. Stop at time limit or essential blocker. Local release and deployment-ready checks may pass independently; actual public deployment and unresolved security findings remain partial until verified.
- Return only status, tests/coverage, localhost URL, private credential file path (not contents), Vercel/Render settings and blockers. No extra features.
