<p align="center">
  <img src="frontend/src/assets/reclaimloop.png" width="96" alt="ReclaimLoop brand mark">
</p>

<h1 align="center">ReclaimLoop</h1>
<p align="center"><strong>From visible waste to accountable material recovery.</strong></p>
<p align="center">AI-assisted reporting, coordinated collection, independent evidence review and receipt-backed recycling impact.</p>

<p align="center">
  <a href="https://reclaimloop.vercel.app/"><strong>Open application</strong></a> ·
  <a href="https://reclaimloop.onrender.com/readyz">API readiness</a> ·
  <a href="#watch-the-workflow">Demo walkthrough</a> ·
  <a href="#run-locally">Run locally</a>
</p>

<p align="center">
  <img alt="Arbiter Hacks V1" src="https://img.shields.io/badge/Arbiter%20Hacks%20V1-Rethinking%20Waste-255c45">
  <img alt="Local release tests" src="https://img.shields.io/badge/local%20release-62%20tests%20passed-255c45">
  <img alt="Backend branch coverage" src="https://img.shields.io/badge/branch%20coverage-94.48%25-255c45">
  <img alt="CPU inference" src="https://img.shields.io/badge/median%20CPU%20inference-148.7%20ms-255c45">
</p>

![ReclaimLoop demo title card](docs/media/cover.jpg)

Built by Mohamed Yusuff for **Arbiter Hacks V1 — Rethinking Waste**.

## Try ReclaimLoop — access guide for visitors and judges

> **JUDGES — TRY THE REAL AI WITHOUT SIGNING IN:** The public Report waste → Analyze image flow invokes actual CPU ONNX waste detection and material assessment. No mock prediction or access token is required for this preview.
>
> **THE CORE TECHNICAL DIFFERENTIATOR — FULL FIVE-ROLE RECOVERY:** Report → geospatial deduplication → assignment → collection → independent evidence review → verified recycler receipt → measurable impact. The full workflow requires a valid, operator-issued access token (32–512 characters) for the appropriate role. These are real backend operations, verified in the local release, not a scripted UI simulation. Public five-role sign-in remains unverified; see access details below.

**Public preview (no login required):** Open the [live application](https://reclaimloop.vercel.app/), select **Report waste**, upload a JPEG/PNG/WebP image (keep it under 4.5 MB for the hosted proxy), enter a locality ID such as `demo-area`, and click **Analyze image**. This invokes the actual server-side vision and material assessment path, not a simulated prediction. Inspect the returned bounding boxes, confidence and policy advice.

**Full workspace (authorized operators):** Select **Sign in** and enter an operator-issued access token of **at least 32 characters** (the accepted length is 32–512). An arbitrary 32-character string is not a credential. Tokens are issued privately for the Reporter, Dispatcher, Collector, Recycler and Verifier roles. To change roles, sign out and connect with the corresponding authorized token. Report submission, hotspot search, recovery updates, evidence approval and impact access require the appropriate backend authorization.

**Why access is restricted:** These roles can create reports, change collection assignments, inspect scoped evidence and approve receipts that affect recorded recovery totals. Publishing a privileged token or allowing anonymous role switching would undermine tenant isolation, auditability and the integrity of the impact ledger. The server checks token digests, tenant membership and role permissions; credentials are not embedded in the public frontend or repository.

For hackathon evaluation, the recorded walkthrough and screenshots show the locally verified five-role lifecycle; reviewers can also try the public image-analysis feature without credentials when the API is available. Dedicated isolated judge credentials were generated privately, but the latest reported public authentication check returned a credentials-loading error; full cloud role access is therefore **not verified**. A one-click, isolated judge sandbox with server-controlled demo role switching is a planned accessibility improvement, not a feature of this release. The [local setup](#run-locally) provides a reproducible authorized five-role environment.

## The problem

A waste report is a starting point, not proof of recycling. A photograph can show a littered location without establishing who collected it, what a facility accepted, or how much material actually entered recovery. Duplicate reports can also inflate the apparent workload and unverified estimates can inflate claimed impact.

ReclaimLoop connects these steps with a traceable site, role-scoped handoffs, human evidence review and a verified material ledger. Its primary outcome is **facility-accepted net kilograms by material**, not a count of photographs or pins.

![Decorative illustration of recoverable materials](frontend/src/assets/recovery-materials.webp)

<sub>Illustrative AI-generated brand imagery; not operational evidence.</sub>

## Watch the workflow

![Animated preview of the dispatcher, recycler, measured demonstration impact and verified site](docs/media/recovery-tour.gif)

*Silent excerpt from our recorded local demonstration. It uses a controlled test dataset, not a field recovery claim. The full narrated demo is submitted separately with the hackathon entry.*

| Local demonstration | Verified release evidence |
| --- | --- |
| 5 scoped roles | Reporter, Dispatcher, Collector, Recycler, Verifier |
| 10.2 kg | Accepted net mass from **one verified test receipt** |
| 0 kg | Separate operational dataset in the demonstration |
| 62 tests | 48 backend offline, 8 real integration, 4 frontend, 2 browser flows |
| 94.48% | Backend branch-aware coverage |
| 148.7 ms | Median CPU ONNX smoke inference |
| 0 HIGH / CRITICAL | Findings in the three scanned local release images |

The screenshots below are genuine captures from the recorded local demo at release `7072b83`, before the later UI refinement in `3a4e4ac`. They use synthetic demo records. The current interface includes refined styling, accessible loading feedback and reduced-motion handling. See [UI refinement notes](docs/ui-polish.md).

## How ReclaimLoop works

```mermaid
flowchart LR
    A["Reporter: image + consent"] --> B["CPU ONNX detection"]
    B --> C["Material policy + uncertainty"]
    C --> D["Masked site + deduplication"]
    D --> E["Dispatcher: assign"]
    E --> F["Collector: collect + deliver"]
    F --> G["Verifier: cleanup review"]
    G --> H["Recycler: weighing + receipt digest"]
    H --> I["Verifier: receipt approval + close"]
    I --> J["Accepted kilograms ledger"]
```

### 1. Report waste and inspect the AI result

![Reporter workspace and image intake form](docs/media/report.jpg)

A reporter uploads a JPEG, PNG or WebP, provides location and consent, and analyzes the image. Server-side CPU ONNX inference returns normalized bounding boxes and model confidence. The general-litter detector deliberately does not pretend to identify a particular recyclable material. Locality and contamination policies govern advice; insufficient evidence returns an undetermined result. The server validates upload size, image dimensions, digest and model provenance.

### 2. Locate a site without duplicating work

![Masked hotspot results and offline map grid](docs/media/hotspots.jpg)

MongoDB GeoJSON and a 2dsphere index search nearby sites across cell boundaries. Exact image repeats within 30 m can attach to one site; distinct but nearby images are flagged for review instead of merged on an uncalibrated similarity score. Idempotency keys protect retries. A masked location and a keyboard-accessible results list limit precise-location disclosure.

The demo intentionally uses an offline map grid with no external street tiles; the accessible site result is available even when a street basemap is not. Exact coordinates are restricted to authorized recovery actors.

### 3. Coordinate collection

![Dispatcher assignment and recovery status for a demonstration site](docs/media/dispatch.jpg)

A dispatcher triages the report and assigns a collector and an accepting recycler. Only the assigned collector may accept, move, collect and deliver the site. Revision checks prevent stale state updates; transitions and audit records commit together.

### 4. Review cleanup evidence and verify the receipt

![Recycler workspace with material and weighing fields](docs/media/receipt.jpg)

The collector submits an after-cleanup photo for independent verification. The system checks assignment, location, capture time and evidence reuse, and provides model hints. A human verifier must review the before/after evidence; model output alone cannot establish that a location has been cleaned.

The recycler enters a material, gross mass, tare and net mass, and an acknowledged receipt identifier. The facility retains the original receipt; ReclaimLoop records its SHA-256 digest and structured weighing. A separate verifier reviews the evidence, approves the receipt and closes the recovery.

![Verified recovery with a test receipt and audit-linked weighing](docs/media/closed.jpg)

The demonstration uses controlled test evidence; it does not independently establish visible field cleanup. Receipt identity and digest uniqueness, exact integer-gram accounting and transactional writes prevent duplicate impact credit.

### 5. Measure recovery, not activity

![Demo impact summary with 10.2 kilograms and one verified test receipt](docs/media/impact.jpg)

The impact dashboard aggregates only unique approved receipts linked to closed recoveries. It separates the **Demo** and **Operational** datasets, reports accepted mass by material and keeps modeled estimates distinct. CO₂e remains unavailable without authoritative regional factors. Volume is not estimated without measurements.

## Architecture

```mermaid
flowchart TB
    U["Five-role React / Vite workspace"]
    U -->|"Same-origin HTTPS"| P["Vercel proxy / local Nginx"]
    P --> API["FastAPI + Pydantic v2"]
    subgraph App["Application services"]
        API --> AUTH["Scoped session / actor authorization"]
        API --> V["Detection + material policy"]
        API --> S["Geospatial intake + idempotency"]
        API --> W["Recovery state machine + reviews"]
        API --> I["Verified receipt impact"]
    end
    V --> M["Pinned YOLOv8 ONNX<br/>CPU inference"]
    S --> DB[("MongoDB replica set / Atlas<br/>GeoJSON + 2dsphere")]
    W --> DB
    I --> DB
    DB --> L["Audit events + receipt identity<br/>transactional ledger"]
```

| Layer | Implementation |
| --- | --- |
| Frontend | React, TypeScript, Vite, MapLibre, Lucide |
| API | FastAPI, Pydantic v2, scoped actors, explicit request contracts |
| Vision | ONNX Runtime CPU, SHA-256-pinned CamThink litter YOLOv8, normalized boxes |
| Storage | MongoDB replica set / Atlas, spatial indexes, transactional state and ledger |
| Edge | Vercel same-origin rewrites or local Nginx HTTPS |
| Verification | Pytest, Vitest, Playwright Chromium, axe-core, Ruff, mypy |
| Release security | Non-root Docker images, Trivy, Bandit, dependency and secret audits |

### Evidence and privacy safeguards

- Private blurred derivatives and evidence digests are retained; original uploaded bytes are discarded.
- Role and tenant boundaries constrain access and mutation. Bearer tokens are provisioned privately, and the application retains token hashes server-side.
- Idempotency and optimistic revision checks prevent duplicate updates and lost writes.
- MongoDB transactions couple state changes, audit records and receipt uniqueness; integration tests cover rollback and retry.
- A missing compatible inference model fails explicitly. No fake detections are substituted.
- Local Compose uses TLS, origin checks, rate limits, restrictive security headers and least-privilege runtime containers.

## Technical verification

![Local release verification results: 62 tests, 94.48% branch coverage, 148.7 ms median inference and zero high or critical findings in three scanned images](docs/media/verification.jpg)

Evidence: [release and security](docs/phase-9-release.md) · [phase results](docs/phase-status.md) · [UI gates](docs/ui-release-gates.md) · [quality gate](docs/quality-gate.md).

The later UI refinement passed the reported five-role Chromium flows, accessibility, real ONNX and MongoDB integration, code quality and security gates; the rebuilt web image reported zero HIGH/CRITICAL findings. The initial unrefined baseline had an unclassified cleanup-button timeout. Public deployment readiness and the full cloud lifecycle are separate from the verified local release.

## Run locally

Prerequisites: Python 3.12, Node.js 24, Docker Compose/OpenSSL for the HTTPS release, an authorized MongoDB replica set or Atlas database, and the pinned ONNX artifact. See the [model guide](docs/phase-1-detection.md) for model provenance, digest and smoke configuration.

### Developer mode

```bash
git clone https://github.com/Mohamed-529/Recycle--waste.git
cd Recycle--waste
python -m venv .venv
# Activate the virtual environment for your shell.
pip install -r backend/requirements-dev.txt
cd frontend
npm ci
cd ..
```

Provision private role credentials and configure `WASTE_MONGO_URI` (or `WASTE_MONGO_URI_FILE`), `WASTE_MONGO_DATABASE`, `WASTE_CREDENTIALS_PATH` and the model variables using the [demo setup](docs/submission-demo.md) and [configuration guide](docs/phase-9-release.md). Keep all secrets outside Git. Run the API and Vite in separate terminals:

```bash
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8190
```

```bash
cd frontend
npm run dev
```

### Reproducible HTTPS container release

```bash
python deploy/provision.py /private/reclaimloop-runtime /private/litter.onnx --digest 1b8606853e91e889ed6a9d4b8807357143cdab8f55d051fdf9bc097fe5d735e1
docker compose -f deploy/compose.yaml --env-file /private/reclaimloop-runtime/release.env up --build -d --wait
curl --cacert /private/reclaimloop-runtime/tls.crt https://localhost:8443/readyz
```

Use the private, generated five-role credentials to reproduce the demo on an isolated database. Never publish them.

### Deploy to the cloud

- [Vercel frontend](https://reclaimloop.vercel.app/) — root `frontend`, `npm ci`, `npm run build`, output `dist`.
- [Render API](https://reclaimloop.onrender.com/readyz) — pinned runtime and model fetch in [render.yaml](render.yaml).
- MongoDB Atlas — private replica-set URI, dedicated database and scoped credentials.

Follow the [release guide](docs/phase-9-release.md) for exact environment variables, secret files, readiness probes, and upload/memory constraints. Public services may experience cold starts; public end-to-end status remains unverified.

### Validate the workflow

```bash
python scripts/ui_gate.py
```

Configure a compatible model and an isolated test replica set (`WASTE_TEST_MONGO_URI`) first. Do not run integration tests against live operational records.

## Repository map

```text
backend/
  app/        Detection, policy, geospatial, workflow, receipts, impact
  tests/      Unit, API, real integration and regression tests
frontend/
  src/        Role workspaces, recovery views, map and impact UI
  tests/      Browser workflows
deploy/       TLS container configuration, provisioning and runtime locks
scripts/      Combined quality and security gates
docs/         Contracts, demo, evidence, architecture and provenance
```

## Impact, limitations and next steps

A field pilot would measure facility-accepted kilograms by material, verified receipt rate, time from report to collection, and the proportion of reports that remain unassigned or undetermined. Real-world evaluation needs partnering collectors and facilities, validated local acceptance policies, held-out regional vision calibration and receipt audits. The demonstration is not a claim of real-world diversion, classifier accuracy or avoided carbon emissions.

Next: validate two material streams with local partners, calibrate detection and abstention, improve field evidence capture and measure recovery throughput on a small authorized pilot.

## Sources and attribution

ReclaimLoop's implementation and visuals are presented as its own work; earlier architecture research drew on [JunkSnap](https://github.com/Girish-Garg/JunkSnap). See the [source and license register](docs/source-provenance.md) for the research basis, independent implementation boundaries and upstream terms, and [model provenance](docs/phase-1-detection.md) for the pinned detector and fixture. Reference code, media and weights are not included by this documentation update.
