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

## Optional vendor reference map (local, never scan recursively)
These paths are proposed lookup locations, not verified installed files or dependencies.
- TACO labels: `vendor/taco/detector/dataset.py`
- YOLO interface reference: `vendor/ultralytics/ultralytics/models/yolo/model.py`
- Embedding interface: `vendor/open_clip/src/open_clip/factory.py`
- Prior research: `docs/re-01-03-junksnap-audit.md`; source references and license in linked study.
- If a reference is missing, use documented model interfaces or report the blocker; do not invent file contents.
