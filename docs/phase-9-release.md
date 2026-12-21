# ReclaimLoop release and cloud deployment

## 1. Hardened local HTTPS container setup

Use Docker Engine with Compose, Python 3.12, Node 24, and OpenSSL. All three runtime images (`deploy/Dockerfile.api`, `deploy/Dockerfile.web`, `deploy/Dockerfile.mongo`) are multi-stage, run as non-root with `cap_drop: [ALL]` and `no-new-privileges:true`, and pin base image digests:
- **API (`loopline-api`)**: `ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09` with security upgrades applied, Python 3.12 venv from pinned `deploy/runtime.lock`, `pip` removed, running as `10001:10001`.
- **Web (`loopline-web`)**: `node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202` build stage into `nginx:stable-alpine-slim@sha256:2192246648c6f5e77d39051cc572201eca0eb006a4bad0347eeab4768415b682` with patched BusyBox (`1.37.0-r35`), running as `101:101`.
- **Mongo (`loopline-mongo`)**: `mongo:8.0@sha256:409c6c0c62512e19f2b24460e17d5114ed147d555ef4b782d72c902cb816c81c` with Ubuntu security upgrades applied, `/opt/js-yaml` upgraded to `4.3.2`, and non-server CLI binaries (`gosu`, `mongodb-database-tools`) purged from the runtime image, running as `999:999` on an internal-only Docker network.

Provision a private runtime directory outside the repository checkout. Supply a CA-signed chain and key on an authorized host with `--tls-cert` and `--tls-key`, or omit both to generate a 14-day localhost certificate. Scoped bearer tokens for all five roles are written only to the unmounted `actor-access.json` file (`0600`), while only SHA-256 token digests are mounted into the API container (`actors.json`).

```sh
python deploy/provision.py /private/reclaimloop-runtime /private/litter.onnx --digest 1b8606853e91e889ed6a9d4b8807357143cdab8f55d051fdf9bc097fe5d735e1
docker compose -f deploy/compose.yaml --env-file /private/reclaimloop-runtime/release.env up --build -d --wait
curl --cacert /private/reclaimloop-runtime/tls.crt https://localhost:8443/readyz
```

Model limits and provenance are documented in [Phase 1](phase-1-detection.md). Empty `policies.json` (`[]`) yields honest `unknown` recyclability and empty `factors.json` (`[]`) yields `null` modeled CO₂e. Nginx binds to `127.0.0.1:8443` by default, rejects foreign browser `Origin` headers with `403`, enforces `12r/s` rate limits and `9m` body limits, and sets strict CSP (`connect-src 'self'`, `frame-ancestors 'none'`), HSTS, `nosniff`, `Referrer-Policy`, and `Permissions-Policy`. `/readyz` verifies ONNX model initialization, a writable MongoDB replica-set primary, and required GeoJSON/unique indexes.

## 2. Manual Vercel + Render + MongoDB Atlas deployment

Do not commit credentials, Atlas URIs, or ONNX weights to Git. Deploy the backend on Render first, then point Vercel’s same-origin proxy at the Render HTTPS service origin.

### A. Render web service (FastAPI + CPU ONNX backend)
Tracked blueprint: `render.yaml` + `deploy/fetch_model.py`.
- **Root Directory**: `.` (repository root)
- **Runtime**: `Python 3` (`PYTHON_VERSION=3.12.10`)
- **Build Command**:
  `pip install --no-cache-dir --only-binary=:all: --no-deps -r deploy/runtime.lock && pip check && python deploy/fetch_model.py`
- **Start Command**:
  `PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log`
- **Health Check Path**: `/readyz`
- **Render Secret Files** (create in Render Dashboard under *Environment -> Secret Files*, mounted read-only at `/etc/secrets/`):
  - `/etc/secrets/actors.json`: JSON array of `{id, tenant, role, token_sha256}` entries generated locally by `deploy/provision.py` (keep `actor-access.json` private offline).
  - `/etc/secrets/policies.json`: `[]` (or validated locality rules).
  - `/etc/secrets/factors.json`: `[]` (or regional LCA factors).
- **Render Environment Variables**:

| Variable | Example / Safe Value | Notes |
|---|---|---|
| `PYTHON_VERSION` | `3.12.10` | Matches `deploy/runtime.lock` wheels |
| `WASTE_MONGO_URI` | *(set privately in Render Dashboard)* | Atlas `mongodb+srv://...` replica-set URI with scoped DB user & TLS |
| `WASTE_MONGO_DATABASE` | `reclaimloop` | Dedicated application database (never `admin` or test DB) |
| `WASTE_CREDENTIALS_PATH` | `/etc/secrets/actors.json` | SHA-256 actor hashes only |
| `WASTE_POLICY_PATH` | `/etc/secrets/policies.json` | Operator locality policy JSON |
| `WASTE_IMPACT_FACTORS_PATH` | `/etc/secrets/factors.json` | Operator CO₂e factors JSON |
| `WASTE_MODEL_URL` | `https://model.camthink.ai/api/v1/models/litter-detection-yolov8/file?file_id=621` | HTTPS-only build fetch source |
| `WASTE_VISION_PATH` | `.runtime/litter.onnx` | Verified by SHA-256 at build (`fetch_model.py`) and startup (`OnnxYolo`) |
| `WASTE_VISION_DIGEST` | `1b8606853e91e889ed6a9d4b8807357143cdab8f55d051fdf9bc097fe5d735e1` | Pinned CamThink YOLOv8 ONNX file 621 digest |
| `WASTE_VISION_VERSION` | `camthink-litter-yolov8-file-621` | Recorded in detection provenance |
| `WASTE_VISION_LABELS` | `["litter"]` | Output class order |
| `WASTE_VISION_THRESHOLD` | `0.10` | Smoke threshold from model card |

### B. Vercel project (React + Vite frontend with same-origin API proxy)
Tracked configuration: `frontend/vercel.json`.
- **Framework Preset**: `Vite`
- **Root Directory**: `frontend`
- **Install Command**: `npm ci`
- **Build Command**: `npm run build`
- **Output Directory**: `dist`
- **Environment Variables**: None required (bearer tokens exist only in React memory per tab and never in build env or `localStorage`/`sessionStorage`).
- **Same-origin proxy step**: Before or during deployment, set the `destination` host in `frontend/vercel.json` (`https://reclaimloop.onrender.com`) to your actual Render service HTTPS URL so `/api/:path*`, `/healthz`, and `/readyz` proxy same-origin under `connect-src 'self'`.

### C. Platform constraints
- **Memory & workers**: Keep `--workers 1` (`intra_op_num_threads=2` in `OnnxYolo`) so CPU ONNXRuntime + FastAPI fits within Render’s 512 MiB Starter/Free memory ceiling (~170 MiB RSS). Free Render instances sleep after inactivity and incur cold-start latency on wake.
- **Upload payload ceiling**: FastAPI enforces an `8 MiB` image limit, whereas Vercel Hobby edge/rewrite proxy requests cap request bodies at `4.5 MB`; keep uploads under `4.5 MB` when proxying through Vercel Hobby.
- **MongoDB Atlas**: Atlas clusters provide the replica-set primary required for multi-document transactions and `2dsphere` GeoJSON indexes; ensure Render egress IPs are permitted in Atlas Network Access and use a least-privilege database user (`readWrite` on `reclaimloop` only).

## 3. Verification, security scans, and recovery

- Run `python scripts/ui_gate.py` against real ONNX weights and an isolated disposable replica-set database (`WASTE_TEST_MONGO_URI`).
- Run `python deploy/browser_smoke.py /private/reclaimloop-runtime /private/litter.jpg --url https://localhost:18443` against an isolated Compose release.
- Because `mongodb-database-tools` is intentionally excluded from `loopline-mongo`, run `mongodump` / `mongorestore --nsFrom ... --nsTo ...` from a separate ephemeral `mongo:8.0` tools container attached only during maintenance, and verify restored site and receipt counts in an isolated namespace before any production cutover.

### Release verification evidence
- Hardened images `loopline-api:phase9`, `loopline-web:phase9`, and `loopline-mongo:phase9` built cleanly and passed Trivy `image` (`--scanners vuln,secret --severity HIGH,CRITICAL`) and Trivy `config` (`--severity HIGH,CRITICAL deploy/`) scans with **0 CRITICAL, 0 HIGH, 0 misconfigurations, and 0 embedded secrets** (clearing the prior 77 HIGH / 2 CRITICAL Debian API findings and 107 HIGH / 1 CRITICAL Mongo findings).
- `pip-audit` and `npm audit --audit-level=moderate` reported **0 vulnerabilities**; `Bandit` and `detect-secrets` passed with **0 findings**.
- Isolated HTTPS Compose smoke (`https://localhost:18443`) verified local CA TLS trust, `/readyz` returning `200` when healthy and `503` when Mongo is stopped, foreign `Origin` returning `403`, ReclaimLoop visible branding, WCAG 2.1 AA `axe-core` compliance, and the full five-role workflow producing `10.2 kg` of verified `Demo` receipt-backed impact.
- Public Vercel and Render endpoints have been configured. The latest reported frontend check returned HTTP 200; the latest proxy readiness request timed out. Cloud redeployment and public five-role E2E remain unverified.
