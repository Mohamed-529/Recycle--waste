# ReclaimLoop

ReclaimLoop is a waste recovery workspace for Arbiter Hacks V1’s Rethinking Waste track. Capture a site, identify visible litter with pinned CPU ONNX inference, group recurring geospatial reports, coordinate collection, independently verify recycler receipts, and measure facility-accepted kilograms.

## Roles

- **Reporter** analyzes an image and submits an evidence-backed waste report with explicit consent.
- **Dispatcher** triages a site and assigns a scoped collector and recycler facility.
- **Collector** accepts work, records pickup and delivery transitions, and submits after-cleanup evidence.
- **Recycler** submits an acknowledged weighing linked by SHA-256 to its source receipt.
- **Verifier** reviews cleanup and receipt evidence independently and closes recovery.

## Run locally

### 1. Direct development / local demo
Install `backend/requirements-dev.txt` in a Python 3.12 virtual environment and run `npm ci` in `frontend/`. Acquire the reviewed local ONNX artifact (`camthink-litter-yolov8-file-621`, SHA-256 `1b8606853e91e889ed6a9d4b8807357143cdab8f55d051fdf9bc097fe5d735e1`), provision a private `actors.json` outside the repository, and point `WASTE_MONGO_URI` (or `WASTE_MONGO_URI_FILE`) to a replica-set MongoDB or MongoDB Atlas database as described in the [detection](docs/phase-1-detection.md), [geospatial](docs/phase-3-geospatial.md), and [demo](docs/submission-demo.md) guides. Launch FastAPI on `127.0.0.1:8190` and Vite on `127.0.0.1:5173`; Vite proxies `/api` and `/healthz` on the same origin.

### 2. Hardened container release & cloud deployment
Use the [release and deployment guide](docs/phase-9-release.md) for:
- **Local HTTPS Compose**: multi-stage non-root containers, TLS, Nginx origin/rate limits, persistent MongoDB 8.0 replica set, and private secret provisioning (`deploy/provision.py`, `deploy/compose.yaml`).
- **Manual Vercel + Render + MongoDB Atlas**: `frontend/vercel.json` (same-origin API proxy and CSP headers) and `render.yaml` + `deploy/fetch_model.py` (pinned Python 3.12 runtime, SHA-256-verified ONNX acquisition, `/readyz` readiness probe, and Render Secret Files).

## Verification

Run `python scripts/ui_gate.py` with the pinned ONNX fixture and an isolated test replica set (`WASTE_TEST_MONGO_URI`). The combined gate runs frontend ESLint, strict TypeScript + Vite build, Vitest contract tests, `npm audit`, Ruff, mypy, Bandit, `pip-audit`, `pip check`, `detect-secrets`, backend unit/API coverage, real ONNX + MongoDB transaction/GeoJSON integration tests, and Playwright Chromium + WCAG 2.1 AA `axe-core` five-role E2E checks. See [phase evidence](docs/phase-status.md) and the [demo plan](docs/submission-demo.md).

## Limits and attribution

The verified smoke model detects general litter only. Validated locality acceptance policies and field calibration are required before making material-specific recyclability claims. Demonstration receipts are explicitly labeled `Demo` and separated from `Operational` totals; actual field recoveries require participating collectors and recycling facilities. CO₂e estimates remain `null` unless authoritative regional factors are configured. Public hotspot views intentionally expose masked coordinates only and make zero external map-tile requests.

JunkSnap informed the architecture research; ReclaimLoop’s backend, contracts, and UI were authored independently with no copied JunkSnap code, weights, or media. See the [source and license register](docs/source-provenance.md) and model artifact terms in the [detection guide](docs/phase-1-detection.md).
